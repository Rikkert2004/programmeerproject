## Roos

1. Alles wat je niet nodig hebt eruit halen (AGENTS.md)

2. Comments: documenteren bij try/except wat de paden zouden moeten reflecteren.

3. Imports meer doelgericht, niet alles van een package. Meer efficient en dan herkent Zed de functie.

Overige opmerkingen:

- Files in mapje 'static' eventueel opdelen in javascript en css, maar misschien niet toepasselijk omdat er maar 2 bestanden in staan.

- Indentatie is netjes, goed voor de leesbaarheid.

- Op de frontend een mini-verbetering zou zijn om bij het invulveld voor woordenlimiet, het getypte getal automatisch verminderen naar het maximum. (in plaats van een melding na poging tot opslaan)

## Joa

Wist niet zo goed aan te wijzen wat er beter kon. Hij voelde zich een beetje overweldigd door de code en kon het niet in een momentopname uitpluizen. Daarom ook niet veel feedback.

1. Verduidelijken dat de password kolom in de users database table is the hash and not the password itself.

2. Extra comments in code plaatsen.

## Zelf

Ik denk dat mijn python code al met al goed leesbaar is door aardig wat comments en overzichtelijke structuur, maar er kunnen meer comments staan bij individuele code blokken. Html en javascript code is een stuk minder goed leesbaar omdat daar vrijwel geen comments in staan en specifiek bij javascript is de indentatie vaak lastig te volgen, er mist structuur. In python staan er netjes docstrings en een aantal comments. Ik kan me goed vinden in de feedback van Roos en Joa.

1. Comments in html en javascript documenten zetten, ook nog meer comments in python. Bijvoorbeeld bij try/except blokken.
2. Structuur brengen in javascript code. Bijvoorbeeld alle evenlisteners bij elkaar zetten of alle codeblokken groeperen per onderwerp. In beide gevallen met comments aangeven wat wat is.
3. Mijn imports meer specifiek maken, niet zomaar alles van een package importeren, daarnaast commenten waarvoor het gebruikt wordt. Bijvoorbeeld van Flask importeer ik nu alles met *, terwijl ik waarschijnlijk lang niet alle functies gebruik. Dat kan per ongeluk ook zorgen voor name collisions met eigen functies. Daarnaast is het voor lezers duidelijker als de nodige functies daar expliciet vermeld worden, en uiteraard duidelijker als er bij staat waarvoor het is.
4. Bestanden die ik niet meer nodig heb verwijderen. Met name AGENTS.md aangezien ik al een tijd gestopt ben met het gebruiken van Opencode. Dat hoeft simpelweg niet op github te staan.

De overige opmerkingen van Roos zijn in mijn perspectief minimale verbeteringen, waardoor de extra code/mapjes juist meer clutter toevoegen dan functionaliteit. Daar zou ik dus zelf verder niks mee doen.

Misschien zou ik ook nog wel iets van caching kunnen toevoegen om het sneller te maken, maar daar weet ik eigenlijk nog niks van.
