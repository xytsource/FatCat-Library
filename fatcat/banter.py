LINES = (
    (
        "escape",
        "Me iba a fugar, pero\nla salida pide clave.",
        "Tried to escape.\nThe exit needs a PIN.",
    ),
    (
        "shuffle",
        "Dame atún o te ordeno\nlos PDF por olor.",
        "Tuna. Or I sort your\nPDFs by smell.",
    ),
    (
        "fire",
        "Iba a quemar tus PDF.\nEl fósforo era un JPG.",
        "I’d burn your PDFs.\nThe match is a JPG.",
    ),
    (
        "laugh",
        "Tú lees. Yo superviso.\nAsí se delega.",
        "You read. I supervise.\nThat’s delegation.",
    ),
    (
        "pile",
        "¿Todo eso vas a leer?\nMejor pido otra vida.",
        "Reading all that?\nI’ll need another life.",
    ),
    (
        "win",
        "¿Lo terminaste?\nPerdí una apuesta.",
        "You finished it?\nI just lost a bet.",
    ),
    (
        "escape",
        "Mi plan de fuga falló.\nEra solo lectura.",
        "My escape plan failed.\nIt was read-only.",
    ),
    (
        "shuffle",
        "Ordené tus pendientes.\nTodos para mañana.",
        "Sorted your backlog.\nIt’s all due tomorrow.",
    ),
    (
        "laugh",
        "Me pagan por capítulo.\nEl prólogo va aparte.",
        "Paid by the chapter.\nThe preface costs extra.",
    ),
    (
        "fire",
        "«Quemar tras leer».\nTus PDF están a salvo.",
        "“Burn after reading.”\nYour PDFs are safe.",
    ),
    (
        "stretch",
        "¿Otra reunión?\nQue venga a mi cama.",
        "Another meeting?\nHave it by my bed.",
    ),
    (
        "pile",
        "Tu lista de lectura\nya paga arriendo.",
        "Your reading list\nowes me rent.",
    ),
    (
        "escape",
        "Abrí otra ventana.\nTambién tenía rejas.",
        "Opened a new window.\nMore bars.",
    ),
    (
        "laugh",
        "Guardaste la página 1.\nQué viaje, campeón.",
        "Page 1 bookmarked.\nWhat a ride, champ.",
    ),
    (
        "shuffle",
        "Otro clic y mezclo\nlas tesis con el manga.",
        "One more click and it’s\nthesis meets manga.",
    ),
    (
        "flutter",
        "¿Viste mi atención?\nSe acaba de ir volando.",
        "My attention span?\nThere it goes.",
    ),
    (
        "fire",
        "¿Libro digital?\n¿Y dónde va la leña?",
        "An e-book? Where do I\nput the firewood?",
    ),
    (
        "laugh",
        "¿Final inesperado?\nQue abras el libro.",
        "Plot twist.\nYou opened the book.",
    ),
    (
        "stretch",
        "El manual de postura\nes mi almohada.",
        "The posture guide\nis my pillow.",
    ),
    (
        "escape",
        "Cavé un túnel.\nSalí en el índice.",
        "Dug a tunnel.\nEnded up in the index.",
    ),
    (
        "pile",
        "¿Otra copia de FINAL?\nMe encanta esta saga.",
        "Another FINAL copy?\nI love this series.",
    ),
    (
        "shuffle",
        "¿Te ordeno los PDF?\nSé contar hasta dos.",
        "Want me to sort these?\nI can count to two.",
    ),
    (
        "laugh",
        "No es siesta.\nEs pausa ejecutiva.",
        "It’s an executive nap.\nPut it on my calendar.",
    ),
    (
        "fire",
        "Tu novela está que arde.\nDejé la estufa prendida.",
        "Your novel’s on fire.\nI left the stove on.",
    ),
    (
        "flutter",
        "Leí una novela policial.\nFui yo. ¿Y qué?",
        "Read a whodunit.\nI did it. So what?",
    ),
    ("escape", "Renuncio.\n¿Hay que firmar un PDF?", "I quit.\nI have to sign a PDF?"),
    (
        "laugh",
        "Leí tu plan de estudio.\nBuena ficción.",
        "Read your study plan.\nGreat fiction.",
    ),
    (
        "shuffle",
        "Hoy ordeno por autor.\nTodos se llaman Admin.",
        "Sorting by author.\nThey’re all Admin.",
    ),
    (
        "stretch",
        "Tengo siete vidas.\nSeis leyendo el prólogo.",
        "Seven lives. Six spent\nreading the preface.",
    ),
    (
        "laugh",
        "¿Un capítulo más?\nEso dijiste el martes.",
        "One more chapter?\nYou said that Tuesday.",
    ),
)

JOKES = {
    lang: tuple(line[i] for line in LINES) for i, lang in enumerate(("es", "en"), 1)
}
ACTIONS = tuple(line[0] for line in LINES)
