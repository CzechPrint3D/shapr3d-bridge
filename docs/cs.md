# shapr3d-bridge česky

Propojí tvého AI agenta se Shapr3D na Macu nebo ve Windows. Agent přečte návrh, který máš otevřený, změní v něm rozměry
tak, že historie zůstane upravitelná, nebo vymodeluje nový díl a otevře ti ho.

> „Přečti projekt, který mám otevřený v Shapr3D. Jaké má zaoblení?“
>
> „Udělej základnu o 8 mm silnější a vnější zaoblení 3 mm.“ *Kroky historie zůstanou.*
>
> „Přidej do základny čtyři díry pro M3, 5 mm od hran.“
>
> „Navrhni držák na trubku 40 mm a otevři ho v Shapr3D.“

## Rozměry se mění, historie zůstává

Napiš *„udělej krabičku vysokou 34 mm a rohy zaobli 16 mm“* a agent ta čísla změní přímo v historii tvého návrhu. Shapr3D model přepočítá, jako bys nové
hodnoty zadal sám, takže každý krok zůstane upravitelný a můžeš pracovat dál jako dřív. Změněný návrh se otevře jako nový projekt, originál zůstane, jak byl.

<p align="center">
  <img src="images/dimension.png" alt="Před: vysunutí 18 mm, zaoblení 5 mm. Po, se stejnými kroky historie: vysunutí 34 mm, zaoblení 16 mm" width="640">
</p>

Soubor STEP historii nenese, takže díl, který přijde přes něj, je jen těleso, které už po krocích neupravíš. Tady se historie neztratí. Platí to pro délky a úhly
vysunutí, zaoblení, zkosení, skořepin a odsazení a pro proměnné. Když některý krok nevyjde, agent ti to řekne.

## Instalace

Potřebuješ Shapr3D na Macu (macOS 14 nebo novější) nebo ve Windows 11 a program [uv](https://docs.astral.sh/uv/): na Macu `brew install uv`, ve Windows
`winget install astral-sh.uv` a `winget install Git.Git`.

1. Nainstaluj most:

   ```sh
   uv tool install git+https://github.com/CzechPrint3D/shapr3d-bridge@v0.4.0
   ```

2. Dokonči nastavení. Na Macu příkaz otevře správné stránky Nastavení a počká, až povolíš pomocnou aplikaci. Ve Windows se nic povolovat nemusí:

   ```sh
   shapr3d-bridge setup
   ```

   Na Macu: v *Nastavení systému → Soukromí a zabezpečení* zapni **Bridge Helper for Shapr3D** na stránkách **Ovládání zařízení a přístup k datům** (import, export; ve starším macOS
   **Zpřístupnění**) a **Záznam obrazovky a systémového zvuku** (snímky, nepovinné). Když tam není, přetáhni ho do seznamu z okna Finderu, které se otevře.

3. Přidej ho do svého agenta (`claude-code`, `codex` nebo `opencode`, pro ostatní `shapr3d-bridge config`):

   ```sh
   shapr3d-bridge add claude-code
   ```

Otevři novou relaci a zeptej se: „Co mám otevřené v Shapr3D?“

## Dobré vědět

- **Něco nejde?** `shapr3d-bridge doctor` všechno prověří a řekne, co udělat. Nic nemění.
- **Aktualizace:** když vyjde nová verze, agent ti řekne, co přináší, a po tvém souhlasu ji nainstaluje. Můžeš ji spustit i sám: `shapr3d-bridge update`. Z verze 0.2 a starší naposledy ručně instalačním příkazem s `--force`.
- Po aktualizaci restartuj agenta, jinak mu dál běží stará verze (Claude Desktop úplně ukončit, u OpenCode `opencode service restart`).
- Nově vymodelované díly a prvky (díry, držák) jsou skutečná upravitelná tělesa, ale bez historie kroků. Skicovat, přidávat kroky a měnit rozměry uvnitř skic most
  zatím neumí.
- Tvůj projekt zůstává beze změny, výsledek se otevře jako nový. Do otevřeného projektu se díl přidá, jen když o to řekneš.
- Nejdřív dokonči rozdělanou čáru nebo nástroj. Agent do té doby nic neexportuje ani neotevře, takže ti práci nepokazí.
- Na Macu jde Shapr3D při exportu asi na vteřinu dopředu. Most si počká, až přestaneš psát, aby tam nespadly tvoje klávesy. Ve Windows zůstane na pozadí, jen ho neminimalizuj.
- STL ukládá most vždy v milimetrech, i z projektu v palcích.
- Agent spouští kód, kterým díly modeluje, s tvými právy. Nech si ho potvrzovat, hlavně u cizích souborů.
- Most o tobě ani o tvých návrzích nic neposílá. Jen se jednou denně zeptá GitHubu na číslo nejnovější verze; vypneš to příkazem `shapr3d-bridge update off`.
  Co si agent přečte, jde ale do AI modelu, který používáš.
- Funguje i s **lokální AI** na vlastním hardwaru, třeba přes OpenCode. Co agent přečte, pak zůstane u tebe. Postup a naměřené výsledky jsou na stránce
  [Local AI](local-ai.md) (anglicky).

Projekt je neoficiální, se Shapr3D nijak nesouvisí. Podrobnosti jsou v [anglickém návodu](../README.md). Vytvořil [Czech Print 3D](https://www.czechprint3d.cz).
