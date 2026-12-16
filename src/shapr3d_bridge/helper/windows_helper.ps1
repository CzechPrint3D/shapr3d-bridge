# Helper of shapr3d-bridge for Windows: the counterpart of helper/main.swift. The MCP server starts it for one step and it ends again;
# it does nothing on its own. The workflows (import, export) live in Python (app.py).
#
# It reads and presses only elements of the Shapr3D window and of the file dialog Shapr3D opened (a #32770 window of PickerHost under the
# Shapr3D frame), and it only performs the actions listed in $MenuActions and $DialogButtons, plus items of the View menu. It cannot delete,
# share, publish or rename anything.
# Usage: windows_helper.ps1 -In steps.json -Out result.json
# ASCII only: PowerShell 5.1 misreads UTF-8 without a BOM.
param([Parameter(Mandatory)][string]$In, [Parameter(Mandatory)][string]$Out)
$ErrorActionPreference = "Stop"
if ($ExecutionContext.SessionState.LanguageMode -ne "FullLanguage") {  # a company policy (AppLocker, App Control); only plain commands work then
  Set-Content -LiteralPath $Out -Encoding Ascii -Value '{"steps":[],"error":"PowerShell runs in a restricted mode","code":"scripts_blocked"}'
  exit
}
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing
Add-Type @"
using System; using System.Text; using System.Collections.Generic; using System.Runtime.InteropServices;
public static class BridgeWin {
  [StructLayout(LayoutKind.Sequential)] public struct Rect { public int Left, Top, Right, Bottom; }
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr w, out Rect r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr w, IntPtr dc, uint flags);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr w);
  [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr w);
  [DllImport("user32.dll")] public static extern uint GetDpiForWindow(IntPtr w);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(IntPtr value);
  [DllImport("user32.dll")] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr value);
  // Per-monitor v2 where Windows has it (10 1703 and newer), so sizes are real pixels of the monitor the window is on.
  public static void DpiAware() {
    try { if (SetProcessDpiAwarenessContext((IntPtr)(-4)) || SetThreadDpiAwarenessContext((IntPtr)(-4)) != IntPtr.Zero) return; } catch (EntryPointNotFoundException) { }
    SetProcessDPIAware();
  }
  [DllImport("user32.dll")] public static extern IntPtr GetAncestor(IntPtr w, uint flags);
  [DllImport("user32.dll")] public static extern IntPtr GetWindow(IntPtr w, uint cmd);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr p, EnumProc f, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern int GetDlgCtrlID(IntPtr h);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, string l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, StringBuilder l);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  public static string Cls(IntPtr h) { var s = new StringBuilder(256); GetClassName(h, s, 256); return s.ToString(); }
  public static uint Pid(IntPtr h) { uint p; GetWindowThreadProcessId(h, out p); return p; }
  public static IntPtr Control(IntPtr dialog, int id, string cls) {
    IntPtr hit = IntPtr.Zero;
    EnumChildWindows(dialog, (h, x) => { if (GetDlgCtrlID(h) == id && Cls(h) == cls && IsWindowVisible(h)) { hit = h; return false; } return true; }, IntPtr.Zero);
    return hit;
  }
  public static string Text(IntPtr h) { var s = new StringBuilder(2048); SendMessage(h, 0x000D, (IntPtr)2048, s); return s.ToString(); }
}
"@
[BridgeWin]::DpiAware()
$AE = [System.Windows.Automation.AutomationElement]
$Children = [System.Windows.Automation.TreeScope]::Children
$Descendants = [System.Windows.Automation.TreeScope]::Descendants
$Any = [System.Windows.Automation.Condition]::TrueCondition
$Walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
$ExpandPattern = [System.Windows.Automation.ExpandCollapsePattern]::Pattern
$InvokePattern = [System.Windows.Automation.InvokePattern]::Pattern
$ToggleItems = "MenuFlyoutItem", "ToggleMenuFlyoutItem", "MenuFlyoutSubItem", "RadioMenuFlyoutItem"

# Menu actions by name -> localization keys of the path (menu bar title, items...).
$MenuActions = @{ undo = @("Menubar.Edit.title", "General.undo"); redo = @("Menubar.Edit.title", "General.redo")
                  close_project = @("Menubar.File.title", "Menubar.File.closeProject")
                  import_file = @("Menubar.File.title", "Menubar.File.Import.file"); import_new = @("Menubar.File.title", "Menubar.File.importAsNew") }
foreach ($kv in @{ shapr = "Shapr"; step = "Step"; stl = "Stl"; "3mf" = "ThreeMF"; iges = "Iges"; parasolid = "Parasolid"; obj = "Obj"
                   glb = "Gltf"; usdz = "Usdz"; svg = "Svg"; pdf = "Pdf" }.GetEnumerator()) {
  $MenuActions["export_$($kv.Key)"] = @("Menubar.File.title", "Menubar.File.exportTo", "Export.$($kv.Value).shortTitle")
}
# Menu bar items have fixed AutomationIds; the language does not matter for them.
$MenuIds = @{ "Menubar.File.title" = "Titlebar_FileMenu"; "Menubar.Edit.title" = "Titlebar_EditMenu"; "Menubar.View.title" = "Titlebar_ViewMenu" }
# Dialog buttons by name -> localization keys (any of them) and AutomationIds that mean the same button.
$DialogButtons = @{ import = @{ keys = @("ImportExport.Import.title"); ids = @("PrimaryButton") }
                    cancel = @{ keys = @("General.cancel"); ids = @() }; ok = @{ keys = @("General.ok", "Alert.ok"); ids = @() } }

function Fail($code, $text) { $e = New-Object Exception($text); $e.Data["code"] = $code; throw $e }
function Condition($property, $value) { New-Object System.Windows.Automation.PropertyCondition($property, $value) }
function Clean([string]$s) { $s.Replace("&", "").Trim().TrimEnd([char[]]@([char]0x2E, [char]0x20, [char]0x2026)).ToLowerInvariant() }  # no "...", no access key

function Get-AppIds { @(Get-Process Shapr3D -ErrorAction SilentlyContinue | ForEach-Object Id) }
# The frame of a Store app belongs to ApplicationFrameHost, its content to the app's own process.
function Get-Frames {
  $ids = Get-AppIds
  if (-not $ids) { return }
  foreach ($w in $AE::RootElement.FindAll($Children, $Any)) {
    try {
      $own = $ids -contains $w.Current.ProcessId
      if (-not $own -and $w.Current.ClassName -eq "ApplicationFrameWindow") {
        foreach ($c in $w.FindAll($Children, $Any)) { if ($ids -contains $c.Current.ProcessId) { $own = $true; break } }
      }
      if ($own) { $w }
    } catch { }  # a window that closed in the meantime
  }
}
function Get-Core { foreach ($f in @(Get-Frames)) { $c = $f.FindFirst($Children, (Condition $AE::ClassNameProperty "Windows.UI.Core.CoreWindow")); if ($c) { return $c } } }
# A search through the whole window takes seconds in a project with a long history. The menu bar, the back button, the bar of a tool and the
# History panel are direct children of the page, so only those are looked at; the whole window only if it is built differently.
function Find-Id($core, $id) {
  if (-not $core) { return }
  $c = Condition $AE::AutomationIdProperty $id
  $root = $core.FindFirst($Children, (Condition $AE::AutomationIdProperty "RootFrame"))
  if ($root) {
    foreach ($page in $root.FindAll($Children, $Any)) {
      $bar = $page.FindFirst($Children, (Condition $AE::AutomationIdProperty "MenuBar"))
      if ($bar) { return $(if ($id -like "Titlebar_*") { $bar } else { $page }).FindFirst($Children, $c) }
    }
  }
  $core.FindFirst($Descendants, $c)
}

# The common file dialog (#32770) of PickerHost, a child of the Shapr3D frame. Anything else is never touched.
function Get-FileDialog {
  $pickers = @(Get-Process PickerHost -ErrorAction SilentlyContinue | ForEach-Object Id)
  if (-not $pickers) { return }
  foreach ($f in @(Get-Frames)) {
    foreach ($d in $f.FindAll($Children, (Condition $AE::ClassNameProperty "#32770"))) {
      try { if ($pickers -contains $d.Current.ProcessId) { return $d } } catch { }
    }
  }
}
function Assert-FileDialog([IntPtr]$h) {  # checked again right before every message
  $pickers = @(Get-Process PickerHost -ErrorAction SilentlyContinue | ForEach-Object Id)
  $frame = [BridgeWin]::GetAncestor($h, 2)  # GA_ROOT
  $frameOk = @(Get-Frames | Where-Object { [IntPtr]$_.Current.NativeWindowHandle -eq $frame -or [IntPtr]$_.Current.NativeWindowHandle -eq [BridgeWin]::GetWindow($h, 4) }).Count -gt 0
  if (-not ([BridgeWin]::IsWindow($h) -and [BridgeWin]::Cls($h) -eq "#32770" -and $pickers -contains [int][BridgeWin]::Pid($h) -and $frameOk)) {
    Fail "dialog_changed" "the file dialog is gone or does not belong to Shapr3D"
  }
}
function Get-FileField($d) {
  $h = [IntPtr]$d.Current.NativeWindowHandle
  $save = [BridgeWin]::Control($h, 1001, "Edit")
  if ($save -ne [IntPtr]::Zero) { return @{ kind = "save_panel"; dialog = $h; field = $save } }
  $open = [BridgeWin]::Control($h, 1148, "Edit")
  if ($open -ne [IntPtr]::Zero) { return @{ kind = "open_panel"; dialog = $h; field = $open } }
  return @{ kind = "other"; dialog = $h; field = [IntPtr]::Zero }
}
# Fill in the file name and confirm. The click is posted, never sent: a synchronous click from another process makes the dialog fail
# with RPC_E_CANTCALLOUT_ININPUTSYNCCALL.
function Submit-FileDialog($kind, [string]$path) {
  $d = Get-FileDialog
  if (-not $d) { Fail "no_$kind" "the file dialog is not open" }
  $f = Get-FileField $d
  if ($f.kind -ne $kind) { Fail "$($kind)_changed" "the file dialog does not look as expected" }
  Assert-FileDialog $f.dialog
  [void][BridgeWin]::SendMessage($f.field, 0x000C, [IntPtr]::Zero, $path)  # WM_SETTEXT
  if ([BridgeWin]::Text($f.field) -ne $path) { Fail "save_name_failed" "the file name could not be filled in" }
  Assert-FileDialog $f.dialog
  [void][BridgeWin]::PostMessage($f.dialog, 0x0111, [IntPtr]1, [IntPtr]::Zero)  # WM_COMMAND IDOK
  return $path
}

# --- Shapr3D's own translations, so the helper works in every language of the app ---
$script:Tables = $null
function Read-Strings($file) {
  $t = @{}
  foreach ($m in [regex]::Matches([IO.File]::ReadAllText($file, [Text.Encoding]::UTF8), '(?m)^\s*"((?:[^"\\]|\\.)+)"\s*=\s*"((?:[^"\\]|\\.)*)"\s*;')) {
    $t[$m.Groups[1].Value] = $m.Groups[2].Value -replace '\\"', '"' -replace '\\n', "`n"
  }
  $t
}
function Get-Assets {
  $p = Get-Process Shapr3D -ErrorAction SilentlyContinue | Select-Object -First 1
  if (-not $p -or -not $p.Path) { Fail "not_running" "Shapr3D is not running" }
  Join-Path (Split-Path $p.Path) "Assets"
}
# The language whose File and View titles match the menu bar comes first, English last.
function Load-Words {
  if ($script:Tables) { return }
  $assets = Get-Assets
  $en = Read-Strings (Join-Path $assets "language-en\Localizable.strings")
  $bar = @(Get-MenuBar | ForEach-Object { Clean $_.Current.Name })
  $score = { param($t) @("Menubar.File.title", "Menubar.View.title" | Where-Object { $t[$_] -and $bar -contains (Clean $t[$_]) }).Count }
  $best = @("en", $en, (& $score $en))
  if ($best[2] -lt 2) {
    foreach ($dir in Get-ChildItem $assets -Directory -Filter "language-*") {
      if ($dir.Name -eq "language-en") { continue }
      $file = Join-Path $dir.FullName "Localizable.strings"
      if (-not (Test-Path $file)) { continue }
      $t = Read-Strings $file; $k = & $score $t
      if ($k -gt $best[2]) { $best = @($dir.Name.Substring(9), $t, $k) }
      if ($k -ge 2) { break }
    }
  }
  $script:Tables = New-Object Collections.Generic.List[object]
  if ($best[0] -ne "en") { $script:Tables.Add(@($best[0], $best[1])) }
  $script:Tables.Add(@("en", $en))
}
function Words($key) {
  @(foreach ($t in $script:Tables) { foreach ($k in $key, "$key.Win") { if ($t[1][$k]) { Clean $t[1][$k] } } })
}
function Matches-Key($name, $keys) { $w = @($keys | ForEach-Object { Words $_ }); $w -contains (Clean $name) }

# --- menus ---
function Get-MenuBar {
  $core = Get-Core
  if (-not $core) { return }
  $bar = Find-Id $core "MenuBar"
  if ($bar) { @($bar.FindAll($Children, $Any)) }
}
function Get-OpenFlyouts {  # they are in popups next to the content of the window, never inside it
  $c = Condition $AE::ClassNameProperty "MenuFlyout"
  @(foreach ($f in @(Get-Frames)) {
    foreach ($w in $f.FindAll($Children, $Any)) {
      if ($w.Current.ClassName -ne "Windows.UI.Core.CoreWindow") { $w.FindAll([System.Windows.Automation.TreeScope]::Subtree, $c); continue }
      foreach ($x in $w.FindAll($Children, $Any)) { if ($x.Current.AutomationId -ne "RootFrame") { $x.FindAll([System.Windows.Automation.TreeScope]::Subtree, $c) } }
    }
  })
}
function Get-Items($flyout) { @($flyout.FindAll($Children, $Any) | Where-Object { $ToggleItems -contains $_.Current.ClassName }) }
function Close-Menus { foreach ($m in @(Get-MenuBar)) { try { $p = $m.GetCurrentPattern($ExpandPattern); if ($p.Current.ExpandCollapseState -ne 0) { $p.Collapse() } } catch { } } }

# Open a menu bar item and return the items of its flyout.
function Open-Menu($top) {
  Close-Menus
  $top.GetCurrentPattern($ExpandPattern).Expand()
  return Wait-Flyout
}
function Wait-Flyout {
  $end = (Get-Date).AddSeconds(3)
  do {
    $f = @(Get-OpenFlyouts)
    if ($f.Count) { return Get-Items $f[-1] }
    Start-Sleep -Milliseconds 80
  } while ((Get-Date) -lt $end)
  Fail "menu_missing" "the menu did not open"
}
function Open-Sub($item) {
  $count = @(Get-OpenFlyouts).Count
  $item.GetCurrentPattern($ExpandPattern).Expand()
  $end = (Get-Date).AddSeconds(3)
  do {
    $f = @(Get-OpenFlyouts)
    if ($f.Count -gt $count) {  # the submenu is the flyout that does not hold $item
      foreach ($x in $f) { $items = Get-Items $x; if (-not ($items | Where-Object { $_.Current.Name -eq $item.Current.Name })) { return $items } }
      return Get-Items $f[-1]
    }
    Start-Sleep -Milliseconds 80
  } while ((Get-Date) -lt $end)
  Fail "menu_missing" "the submenu `"$($item.Current.Name)`" did not open"
}
# Find a top menu by key (AutomationId first) or by its visible title.
function Find-Top($p, $byKey) {
  $bar = @(Get-MenuBar)
  if (-not $bar) { Fail "menu_missing" "Shapr3D shows no menu bar" }
  if ($byKey) {
    $id = $MenuIds[$p]
    $hit = $bar | Where-Object { ($id -and $_.Current.AutomationId -eq $id) -or (Matches-Key $_.Current.Name @($p)) } | Select-Object -First 1
  } else { $hit = $bar | Where-Object { (Clean $_.Current.Name) -eq (Clean $p) } | Select-Object -First 1 }
  if (-not $hit) { Fail "menu_missing" "menu `"$p`" is not there; available: $(($bar | ForEach-Object { $_.Current.Name }) -join ', ')" }
  $hit
}
# Walk the path and return the final item, with all menus on the way open. The caller closes them.
function Find-MenuItem($path, $byKey) {
  $items = Open-Menu (Find-Top $path[0] $byKey)
  $hit = $null
  for ($n = 1; $n -lt $path.Count; $n++) {
    $p = $path[$n]
    $hit = $items | Where-Object { if ($byKey) { Matches-Key $_.Current.Name @($p) } else { (Clean $_.Current.Name) -eq (Clean $p) } } | Select-Object -First 1
    if (-not $hit) { Close-Menus; Fail "menu_missing" "menu item `"$p`" is not there; available: $(($items | ForEach-Object { $_.Current.Name }) -join ', ')" }
    if ($n -lt $path.Count - 1) { $items = Open-Sub $hit }
  }
  $hit
}
function Press-Menu($path, $byKey) {
  $e = Find-MenuItem $path $byKey
  if (-not $e) { Close-Menus; Fail "refused" "a menu cannot be pressed as a whole" }
  if ($e.Current.ClassName -eq "MenuFlyoutSubItem") { Close-Menus; Fail "refused" "`"$($e.Current.Name)`" is a submenu" }
  if (-not $e.Current.IsEnabled) { Close-Menus; Fail "menu_disabled" "this menu item is not available right now" }
  $o = $null
  if ($e.TryGetCurrentPattern($InvokePattern, [ref]$o)) { $o.Invoke() }
  elseif ($e.TryGetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern, [ref]$o)) { $o.Toggle(); Close-Menus }
  else { Close-Menus; Fail "press_failed" "the menu item cannot be pressed" }
  return @{ pressed = @($path); brought_forward = $false }
}
function Is-ViewMenu($top) { $top.Current.AutomationId -eq "Titlebar_ViewMenu" }

# --- dialogs inside the app: XAML content dialogs show up as Popup windows that hold buttons ---
function Get-Popups {
  $core = Get-Core
  if (-not $core) { return }
  foreach ($p in $core.FindAll($Children, (Condition $AE::ClassNameProperty "Popup"))) {
    try {
      if ($p.FindFirst($Descendants, (Condition $AE::ControlTypeProperty ([System.Windows.Automation.ControlType]::Button)))) { $p }
    } catch { }
  }
}
function Get-Dialog {  # save_panel, open_panel, import_preferences, import_location, other or ""
  $d = Get-FileDialog
  if ($d) { return (Get-FileField $d).kind }
  $p = @(Get-Popups)
  if (-not $p) { return "" }
  Load-Words
  foreach ($x in $p) {
    if (Matches-Key $x.Current.Name @("Import.Preferences.title")) { return "import_preferences" }
    $buttons = @($x.FindAll($Descendants, (Condition $AE::ControlTypeProperty ([System.Windows.Automation.ControlType]::Button))))
    if ($buttons | Where-Object { Matches-Key $_.Current.Name @("Import.Location.current") }) { return "import_location" }
  }
  "other"
}
function Get-PopupButtons { @(foreach ($p in @(Get-Popups)) { $p.FindAll($Descendants, (Condition $AE::ControlTypeProperty ([System.Windows.Automation.ControlType]::Button))) }) }

function Get-ProjectName {
  $back = Find-Id (Get-Core) "MainBackButton"
  if (-not $back) { return "" }
  $e = $Walker.GetNextSibling($back)
  for ($i = 0; $e -and $i -lt 4; $i++) {  # the title follows the back button and the app icon
    if ($e.Current.ControlType -eq [System.Windows.Automation.ControlType]::Text -and $e.Current.Name) { return $e.Current.Name }
    $e = $Walker.GetNextSibling($e)
  }
  ""
}
function Get-Version {
  $p = Get-Process Shapr3D -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($p -and $p.Path) { $m = [regex]::Match($p.Path, 'Shapr3D\.Shapr3D_([\d.]+)_'); if ($m.Success) { return $m.Groups[1].Value } }
  $pkg = Get-AppxPackage -Name Shapr3D.Shapr3D -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($pkg) { [string]$pkg.Version } else { "" }
}
$Internal = '^(Shapr3D\.|Shapr\.|CommonApp\.|Overlay\.|MainMenu_|EditorPage_|DashboardPage_|ItemsSidebar_|DesignHistory|UnitsPopover_|SelectionInfoBar_|RootFrame$|FocusGrabber$|ExpandCollapseChevron$|IndeterminateProgressIndicator$|MainBackButton$)'

function Invoke-Step($s) {
  switch ($s.op) {
    "status" {
      $running = [bool](Get-AppIds)
      $v = @{ running = $running; accessibility = $true; screen_recording = $true; shapr3d_version = (Get-Version) }
      if ($running) {
        $frames = @(Get-Frames)
        $v.minimized = @($frames | Where-Object { [BridgeWin]::IsIconic([IntPtr]$_.Current.NativeWindowHandle) }).Count -gt 0
        $v.project_open = [bool](Find-Id (Get-Core) "Titlebar_EditMenu")
        $panel = Find-Id (Get-Core) "DesignHistorySidebar_Content"
        $v.history_panel = [bool]($panel -and -not $panel.Current.IsOffscreen)  # the red triangles of failed steps are only shown there
        $v.windows = @(if ($frames) { if ($v.project_open) { Get-ProjectName } else { "" } })
        if ($frames) { Load-Words; $v.language = $script:Tables[0][0]; $v.dialog = Get-Dialog } else { $v.language = ""; $v.dialog = "" }
      }
      return $v
    }
    "menu_list" {
      $path = @($s.path | Where-Object { $_ })
      if (-not $path) { $l = @(Get-MenuBar | ForEach-Object { @{ title = $_.Current.Name; submenu = $true } }) }
      else {
        $items = Open-Menu (Find-Top $path[0] $false)
        for ($n = 1; $n -lt $path.Count; $n++) {
          $hit = $items | Where-Object { (Clean $_.Current.Name) -eq (Clean $path[$n]) } | Select-Object -First 1
          if (-not $hit -or $hit.Current.ClassName -ne "MenuFlyoutSubItem") { Close-Menus; Fail "menu_missing" "submenu `"$($path[$n])`" is not there" }
          $items = Open-Sub $hit
        }
        $l = @($items | ForEach-Object { @{ title = $_.Current.Name; submenu = $_.Current.ClassName -eq "MenuFlyoutSubItem"; enabled = $_.Current.IsEnabled } })
        Close-Menus
      }
      return ,$l
    }
    "menu" {
      Load-Words
      if ($s.action) {
        $p = $MenuActions[[string]$s.action]
        if (-not $p) { Fail "refused" "the helper does not perform `"$($s.action)`"" }
        return Press-Menu $p $true
      }
      $path = @($s.path | Where-Object { $_ })
      if ($path.Count -lt 2 -or -not (Is-ViewMenu (Find-Top $path[0] $false))) { Fail "refused" "only items of the View menu can be pressed by path" }
      return Press-Menu $path $false
    }
    "button" {
      $b = $DialogButtons[[string]$s.name]
      if (-not $b) { Fail "refused" "the helper does not press `"$($s.name)`"" }
      Load-Words
      $all = @(Get-PopupButtons)
      $e = $all | Where-Object { (Matches-Key $_.Current.Name $b.keys) -or ($b.ids -contains $_.Current.AutomationId -and $s.name -eq "import" -and (Get-Dialog) -eq "import_preferences") } | Select-Object -First 1
      if (-not $e) { Fail "button_missing" "the button `"$($s.name)`" is not visible" }
      if ($s.name -eq "ok" -and $all.Count -ne 1) { Fail "refused" "this dialog offers a choice, so it is left to the user" }
      if (-not $e.Current.IsEnabled) { Fail "button_disabled" "the button `"$($s.name)`" is disabled" }
      $e.GetCurrentPattern($InvokePattern).Invoke()
      return @{ pressed = [string]$s.name }
    }
    "save" {  # the dialog takes a full path, so nothing has to be searched for afterwards
      $p = Submit-FileDialog "save_panel" ([string]$s.path)
      return @{ name = (Split-Path $p -Leaf); folder = (Split-Path $p) }
    }
    "open_file" { return @{ file = (Submit-FileDialog "open_panel" ([string]$s.path)) } }
    "cancel_save" {
      $d = Get-FileDialog
      if ($d) { $h = [IntPtr]$d.Current.NativeWindowHandle; Assert-FileDialog $h; [void][BridgeWin]::PostMessage($h, 0x0111, [IntPtr]2, [IntPtr]::Zero) }
      return @{}
    }
    "wait_dialog" {  # the kind of dialog that appeared, or "" after the timeout; gone: true waits until none is open
      $timeout = if ($s.timeout) { [double]$s.timeout } else { 10 }
      $end = (Get-Date).AddSeconds($timeout); $gone = [bool]$s.gone
      do {
        $d = Get-Dialog
        if (($d -eq "") -eq $gone) { return @{ dialog = $d } }
        Start-Sleep -Milliseconds 200
      } while ((Get-Date) -lt $end)
      return @{ dialog = $(if ($gone) { Get-Dialog } else { "" }) }
    }
    "dialog_text" {
      $text = @(); $buttons = @()
      foreach ($p in @(Get-Popups)) {
        $text += @($p.FindAll($Descendants, (Condition $AE::ControlTypeProperty ([System.Windows.Automation.ControlType]::Text))) | ForEach-Object { $_.Current.Name } | Where-Object { $_ })
        $buttons += @($p.FindAll($Descendants, (Condition $AE::ControlTypeProperty ([System.Windows.Automation.ControlType]::Button))) | ForEach-Object { $_.Current.Name } | Where-Object { $_ })
      }
      return @{ text = @($text | Select-Object -First 60); buttons = @($buttons | Select-Object -First 20) }
    }
    "labels" {
      $max = if ($s.max) { [int]$s.max } else { 800 }
      $list = New-Object Collections.Generic.List[string]
      $core = Get-Core
      if ($core) {
        foreach ($e in $core.FindAll($Descendants, $Any)) {
          if ($list.Count -ge $max) { break }
          try { $n = $e.Current.Name; if ($n -and $n -ne $e.Current.AutomationId -and $n -notmatch $Internal) { $list.Add($n) } } catch { }
        }
      }
      return ,$list.ToArray()
    }
    "tool_in_use" {  # a line that is not finished disables the back button, other tools show a bar with Cancel; read without opening a menu,
      $core = Get-Core  # because that would already confirm a number the user is typing
      $back = Find-Id $core "MainBackButton"; $bar = Find-Id $core "ConfirmBar_CancelButton"
      return @{ tool_in_use = [bool](($back -and -not $back.Current.IsEnabled) -or ($bar -and -not $bar.Current.IsOffscreen)) }
    }
    "history_rows" {  # names of the steps that are really in sight; the list also holds rows that are scrolled away
      $rows = New-Object Collections.Generic.List[object]
      $panel = Find-Id (Get-Core) "DesignHistorySidebar_Content"
      $steps = if ($panel -and -not $panel.Current.IsOffscreen) { $panel.FindFirst($Descendants, (Condition $AE::ControlTypeProperty ([System.Windows.Automation.ControlType]::List))) }
      if ($steps) {
        foreach ($e in $steps.FindAll($Children, (Condition $AE::ControlTypeProperty ([System.Windows.Automation.ControlType]::ListItem)))) {
          try { if (-not $e.Current.IsOffscreen) { $rows.Add(@($e.Current.Name, $e.Current.BoundingRectangle.Height)) } } catch { }
        }
      }
      $high = ($rows | ForEach-Object { $_[1] } | Measure-Object -Maximum).Maximum
      return ,@($rows | Where-Object { $_[1] -ge 0.9 * $high } | ForEach-Object { $_[0] })  # a row cut off at the edge may hide its triangle
    }
    "screenshot" {  # the window only, in points like on the Mac (pixels / display scale) and at most max_width wide; max_width null = every pixel
      $w = @(Get-Frames) | Select-Object -First 1
      if (-not $w) { Fail "no_window" "no Shapr3D window found" }
      $h = [IntPtr]$w.Current.NativeWindowHandle; $r = New-Object BridgeWin+Rect
      if ([BridgeWin]::IsIconic($h)) { Fail "minimized" "the Shapr3D window is minimized; Windows pauses it, restore it first" }
      [void][BridgeWin]::GetWindowRect($h, [ref]$r)
      $b = New-Object Drawing.Bitmap(($r.Right - $r.Left), ($r.Bottom - $r.Top))
      $g = [Drawing.Graphics]::FromImage($b); $dc = $g.GetHdc()
      $done = [BridgeWin]::PrintWindow($h, $dc, 2)  # 2 = also content drawn by the graphics card
      $g.ReleaseHdc($dc); $g.Dispose()
      if (-not $done) { $b.Dispose(); Fail "screenshot_failed" "Windows did not give a picture of the window" }
      $dpi = [BridgeWin]::GetDpiForWindow($h); if (-not $dpi) { $dpi = 96 }
      $full = $dpi / 96.0  # pixels per point of this window, on the monitor it is on
      $points = $b.Width / $full
      $k = if ($null -eq $s.max_width) { 1.0 } else { [Math]::Min(1.0, [double]$s.max_width / $points) / $full }  # factor applied to the pixels
      if ($k -lt 1.0) {
        $W = [Math]::Max(1, [int][Math]::Round($b.Width * $k)); $H = [Math]::Max(1, [int][Math]::Round($b.Height * $k))
        $small = New-Object Drawing.Bitmap($W, $H); $g = [Drawing.Graphics]::FromImage($small)
        $g.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic; $g.DrawImage($b, 0, 0, $W, $H); $g.Dispose(); $b.Dispose(); $b = $small
      } else { $k = 1.0 }
      $b.Save([string]$s.path, [Drawing.Imaging.ImageFormat]::Png)
      $v = @{ file = [string]$s.path; window = (Get-ProjectName); width = $b.Width; height = $b.Height; scale = [Math]::Round($full * $k, 4)
              window_points = @([int][Math]::Round(($r.Right - $r.Left) / $full), [int][Math]::Round(($r.Bottom - $r.Top) / $full)) }
      $b.Dispose()
      return $v
    }
    default { Fail "refused" "unknown step $($s.op)" }
  }
}

$done = New-Object Collections.Generic.List[object]
$result = @{ steps = $done }
try {
  $steps = Get-Content -Raw -Encoding UTF8 $In | ConvertFrom-Json  # PowerShell 5.1 hands the array over as one object: enumerate it here
  foreach ($s in $steps) {
    if (-not (Get-AppIds) -and $s.op -ne "status") { Fail "not_running" "Shapr3D is not running" }
    $done.Add((Invoke-Step $s))
  }
} catch {
  $result.error = $_.Exception.Message
  $result.code = if ($_.Exception.Data["code"]) { $_.Exception.Data["code"] } else { "error" }
}
[IO.File]::WriteAllText($Out, (ConvertTo-Json $result -Depth 8 -Compress), (New-Object Text.UTF8Encoding $false))
