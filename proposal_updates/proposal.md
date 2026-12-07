# Projectvoorstel
## Wat vragen
1. Het probleem

Er gaat ontzettend veel tijd verloren aan het plannen en regelen van alle promotie van een vereniging terwijl dit bijna volledig geautomatiseerd kan, daarnaast kan het proces vele malen overzichtelijker. Er is in elk verenigingsbestuur iemand verantwoordelijk voor beheren van promotie en dit wordt gezien als de hoofdtaak van een fulltime bestuursfunctie, omdat het ontzettend veel administratief werk is om voor 50 activiteiten in een semester een schema te maken en te zorgen dat diegene zelf en de commissies van de activiteiten een goed overzicht hebben. 

2. Verwachte gebruikers

In ieder geval de commissaris activiteiten van biologenvereniging Congo, maar daarnaast zou het bruikbaar moeten zijn door andere verenigingen, al is dat niet de hoofdzaak. Dit zijn in ieder geval mensen die verstand zullen hebben van promotie.

3. Setting van gebruik

op de laptop of computer van een gebruiker, deze zal moeten inloggen om bij eigen gegevens in de database te kunnen. Er is een redelijk groot scherm en een toetsenbord aanwezig.

4. Wat doet jouw oplossing anders of beter dan bestaande oplossingen? Wat is je niche? Bijvoorbeeld:

Deze app is ontworpen voor een studievereniging. Het lost hun specifieke eisen en problemen op, wat een generieke app niet kan.
  
## Schets je oplossing

Even wat lingo:
- Jaarplanning: Alle activiteiten zoals gepland over een semester (verwarrend, I know)
- Promo: promotie
- Promotiemateriaal: een poster, whatsapp-bericht, instagram-post of story.
- Promotiemoment: Wanneer er promotiemateriaal gepost moet worden op ofwel instagram (post/story) ofwel whatsapp. Of er moet een poster geprint en opgehangen worden.
- Promotieschema: De planning van hoeveel dagen voor een activiteit elk promotiemoment is.

Basisconcept:
Een webapp voor het genereren en daarna met de hand aanpassen van custom promotieschema's obv een lijst activiteiten in een semester en een ideaal promotieschema zoals ingesteld door de gebruiker. Dit includeert wanneer het daadwerkelijk gepost moet worden en wanneer de inzendingsdeadline is. Er wordt een overzichtelijke jaarplanning gegenereerd waarbij promotiekanaal, post-type en activiteit te zien zijn en er kan een planning van promotiemomenten gegenereerd worden. Zo zal de gebruiker in 1 klap ontzettend efficient de planning opstellen voor het gehele semester.

Gebruikservaring:
1. Gebruiker wordt geprompt om in te loggen of te registreren
2. In de menubalk verschijnen opties en je krijgt een jaarplanning overzicht te zien, 'homepage'
3. Gebruiker maakt promokanelen en -types aan en specificeert mogelijke dagen van de week
4. Gebruiker maakt een promoschema aanmaken
3. Gebruiker kan in 1x meerdere activiteiten aanmaken door een lijst van gegevens in te vullen
4. Gebruiker wordt teruggestuurd naar het overzicht met activiteiten toegevoegd en kan hier zelf in schuiven
5. Gebruiker (markeert eventueel activiteiten om te excluderen en) genereert dan alle promoschema's met een knop en kan daarna handmatig aanpassen
7. Gebruiker exporteert het schema naar lijsten voor commissies en voor het totaal.

Schetsen:

<figure>
    <img src="inlog.jpeg" width="400"
         alt="inlog pagina">
    <figcaption>inlog pagina.</figcaption>
</figure>

<figure>
    <img src="overzicht.jpeg" width="400"
         alt="overzicht pagina">
    <figcaption>overzicht pagina.</figcaption>
</figure>

<figure>
    <img src="activiteit.jpeg" width="400"
         alt="activiteit-toevoegen pagina">
    <figcaption>activiteit-toevoegen pagina.</figcaption>
</figure>

<figure>
    <img src="kanalen.jpeg" width="400"
         alt="kanalen beheren pagina">
    <figcaption>kanalen beheren pagina.</figcaption>
</figure>

## Features

Essentiele features:
- De gebruiker kan activiteiten (bijv ook meerdaags of terugkerend) inplannen en schuiven in een jaarplanning, en de bijbehorende gegevens kunnen ingevuld worden.
- Er wordt een overzichtelijke jaarplanning getoond van de activiteiten en later ook de promomomenten die je kan verstoppen of tonen
- Jaarplanning inclusief promo kan gereset worden 
- De gebruiker kan promokanalen instellen zoals 'Whatsapp' of 'Instagram Story'
(om het overzichtelijk te houden en later de daglimieten mogelijk te maken)
- De gebruiker kan promotypes instellen met specificaties: (Instagram Story, 4 dagen vooraf, .png/.jpg/.MP4, 1080x1920px, overige opmerking)
(essentieel voor de commissies om alle info direct te krijgen, anders moet er alsnog contact opgenomen worden)
- Per promotype kunnen mogelijke dagen van de week ingesteld worden. Bijvoorbeeld; geen whatsapp-berichten in het weekend of alleen posters printen op maandagen
(Programma zal niet gebruikt worden als er promo gepland wordt op dagen dat diegene niet beschikbaar is)
- De gebruiker kan een standaard promoschema instellen, met bepaalde promotypes een specifiek aantal dagen vooraf aan de activiteit
(wordt gebruikt voor het genereren)
- Promoschema's voor alle activiteiten kunnen in 1 keer gegenereerd worden met een druk op de knop
(het kern doel van de webapp)
- De gebruiker kan promomomenten zelf verschuiven, verwijderen of toevoegen (evt vooraf aan generatie)
(er zijn afwijkende activiteiten en er zullen dagen zijn waar promokanalen ten overvloeden volgepland worden)
- Promoschema's kunnen geexporteerd worden in een lijst per activiteit 
(om op te sturen naar organisatoren)
- Een totaal promo-overzicht kan geexporteerd worden in een datasheet of te kopieren naar een datasheet
(voor het zelf dagelijks plaatsen van de juiste promotie en dit afvinken in bijv excel)

Non-essentiele features op volgorde:
- Er kan een daglimiet ingesteld worden per promotype of -kanaal, dagen die over het daglimiet gaan, worden highlighted.
- Afwijkende activiteiten kunnen gemarkeerd worden om ze te excluderen van het algoritme.
- Activiteiten die nog geen promomomenten hebben worden highlighted.
- Promomomenten en bijbehorende activiteit worden allen highlighted als er 1 geselecteerd word.
- Als een activiteit verplaatst wordt zullen bijbehorende promomomenten meeschuiven.
- Promoschema's kunnen geexporteerd worden naar WordPress met een API connectie die dit als metadata van activiteitproducten zal opslaan voor gebruik voor verdere functionaliteit buiten de scope van sit vak: Hierdoor kan de organisator de schema's automatisch inzien en kan later promomateriaal ingeleverd worden via dat bestaand platform. Ook kan dan de admin inzien welk materiaal ingeleverd is en afvinken of het al geplaatst is of niet. Ik zou dan zelfs zo ver willen gaan om notificatiemails te sturen naar organisatoren voor naderende promo-deadlines.
- Gebruiker kan 'organisatoren' aanmaken en selecteren per activiteit, dit wordt overgezet naar 'brands' in WordPress export.
- Meerdere jaarplanningen inclusief promo kunnen opgeslagen worden.
- De activiteiten kunnen geexporteerd worden naar een google calendar.
- Fixing-algoritme: Met een druk op de knop zal de planning veranderd worden om te zorgen dat op geen enkele dag het daglimiet van een promotiekanaal overschreden wordt (of op zo min mogelijk dagen) door promotiemomenten te verschuiven binnen gespecificeerde limieten. Er wordt een voorkeur gelegd op meerdere kleine verschuivingen dan enkele grote en een voorkeur voor eerdere promotie liever dan latere. Er promomomenten gemarkeerd worden die niet meer verplaatst mogen worden.


## Requirements

Ik denk in ieder geval alle packages van books, omdat ik ook een webapp in combinatie met een database ga gebruiken:
- Flask
- Flask-Session
- Flask-SQLAlchemy
- psycopg2-binary
- SQLAlchemy
- Werkzeug
- requests

Gegevensbronnen:
Eigenlijk geen, maar ik zal wel de WooCommerce REST API gebruiken voor het creëren van producten obv de activiteiten in de webapp. Maar dit is een non-essentiele feature, dus gebeurt waarschijnlijk pas na het vak als ik denk dat het project daadwerkelijk bruikbaar is in de praktijk. In dat geval krijg ik toegang tot de API via de vereniging waar ik al in de ict commissie zit, dat komt zeker goed.

## Wat wordt moeilijk?

De grootste uitdaging zal zijn om een overzichtelijke kalender structuur te maken voor de jaarplanning, alle informatie simpel zichtbaar maken zonder dat het heeeeel druk wordt. Desnoods zou ik het kunnen veranderen naar een lijst van dagen waar je doorheen scrollt.

Slepen van promomomenten en activiteiten in de kalender netjes responsive en gebruiksvriendelijk maken. Desnoods kan de datum tekstueel aangepast worden na het openen van een activiteit.

Het creëren van WordPress producten op basis van de activiteiten en promomomenten met een druk op de knop. De koppeling is vrij lastig denk ik. Gelukkig is dit een extra stap.

## Projectgegevens

Promoplan: Jaarplanning & Promotieschema generator met WordPress synchronisatie
Rik Arendsen
