# shapr3d-bridge česky

Propojí tvého AI agenta se Shapr3D na Macu. Agent přečte návrh, který máš otevřený, upraví díl nebo vymodeluje nový a otevře ti ho.

> „Přečti projekt, který mám otevřený v Shapr3D. Jaké má zaoblení?“
>
> „Udělej základnu o 8 mm silnější a vnější zaoblení 3 mm.“ *Kroky historie zůstanou.*
>
> „Přidej do základny čtyři díry pro M3, 5 mm od hran.“
>
> „Navrhni držák na trubku 40 mm a otevři ho v Shapr3D.“

## Instalace

Potřebuješ Mac s macOS 14 nebo novějším, Shapr3D a [uv](https://docs.astral.sh/uv/) (`brew install uv`).

1. Nainstaluj most:

   ```sh
   uv tool install git+https://github.com/CzechPrint3D/shapr3d-bridge@v0.2.1
   ```

2. Povol pomocnou aplikaci. Příkaz otevře správné stránky Nastavení a počká na tebe:

   ```sh
   shapr3d-bridge setup
   ```

   V *Nastavení systému → Soukromí a zabezpečení* zapni **Bridge Helper for Shapr3D** na stránkách **Ovládání zařízení a přístup k datům** (import, export; ve starším macOS
   **Zpřístupnění**) a **Záznam obrazovky a systémového zvuku** (snímky, nepovinné). Když tam není, přetáhni ho do seznamu z okna Finderu, které se otevře.

3. Přidej ho do svého agenta (`claude-code`, `codex` nebo `opencode`, pro ostatní `shapr3d-bridge config`):

   ```sh
   shapr3d-bridge add claude-code
   ```

Otevři novou relaci a zeptej se: „Co mám otevřené v Shapr3D?“

## Dobré vědět

- Změna rozměru existujícího kroku (délka vysunutí, poloměr zaoblení, tloušťka stěny) zachová historii. Shapr3D model přepočítá a agent ti řekne, když některý krok nevyjde.
- Po aktualizaci restartuj agenta, jinak mu dál běží stará verze (Claude Desktop úplně ukončit, u OpenCode `opencode service restart`).
- Nově vymodelované díly a prvky jsou skutečná upravitelná tělesa, ale bez historie kroků. Skicovat a přidávat kroky přímo v aplikaci most neumí.
- Tvůj projekt zůstává beze změny, výsledek se otevře jako nový. Do otevřeného projektu se díl přidá, jen když o to řekneš.
- Při exportu jde Shapr3D asi na vteřinu dopředu. Chvíli nepiš.
- Agent spouští kód, kterým díly modeluje, s tvými právy. Nech si ho potvrzovat, hlavně u cizích souborů.
- Most nic nikam neposílá. Co si agent přečte, jde ale do AI modelu, který používáš.
- Funguje i s **lokální AI** na vlastním hardwaru, třeba přes OpenCode. Co agent přečte, pak zůstane u tebe. Postup a naměřené výsledky jsou na stránce
  [Local AI](local-ai.md) (anglicky).

Projekt je neoficiální, se Shapr3D nijak nesouvisí. Podrobnosti jsou v [anglickém návodu](../README.md). Vytvořil [Czech Print 3D](https://www.czechprint3d.cz).
