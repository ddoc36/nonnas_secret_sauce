"""The one small surprise of the desktop app (the same as the phone app): type "nonna" in the search box and a recipe
card appears, with one of the dishes of the jars: its name and jar, the ingredients (for 4 people), every step, and a
proverb. Decoration only: nothing is saved and nothing touches the vault."""
import random

import customtkinter as ctk

import i18n
from i18n import t

RECIPES = {
 "sugo": {
  "it": {
   "ing": [
    "320 g di pasta corta (fusilli o penne)",
    "700 g di passata di pomodoro",
    "1 cipolla piccola",
    "1 spicchio d'aglio",
    "4 cucchiai di olio extravergine d'oliva",
    "6–8 foglie di basilico",
    "Sale q.b.",
    "Parmigiano grattugiato (facoltativo)"
   ],
   "steps": [
    "Trita finemente la cipolla e falla appassire a fuoco dolce nell'olio con lo spicchio d'aglio intero, per 5–6 minuti, senza farla scurire.",
    "Togli l'aglio, versa la passata, sala leggermente e aggiungi due foglie di basilico.",
    "Cuoci a fuoco basso con il coperchio socchiuso per 25–30 minuti, mescolando ogni tanto, finché il sugo si addensa.",
    "Nel frattempo porta a bollore abbondante acqua salata e cuoci la pasta al dente.",
    "Scola la pasta, versala nella pentola del sugo e falla saltare un minuto a fuoco vivo.",
    "Spegni, aggiungi il basilico spezzettato a mano e un filo d'olio a crudo. Servi con parmigiano a piacere."
   ]
  },
  "en": {
   "ing": [
    "320 g short pasta (fusilli or penne)",
    "700 g tomato passata",
    "1 small onion",
    "1 garlic clove",
    "4 tbsp extra virgin olive oil",
    "6–8 basil leaves",
    "Salt to taste",
    "Grated parmesan (optional)"
   ],
   "steps": [
    "Chop the onion finely and soften it over low heat in the oil with the whole garlic clove, 5–6 minutes, without browning.",
    "Remove the garlic, pour in the passata, add a little salt and two basil leaves.",
    "Simmer over low heat with the lid ajar for 25–30 minutes, stirring now and then, until the sauce thickens.",
    "Meanwhile bring plenty of salted water to the boil and cook the pasta al dente.",
    "Drain the pasta, tip it into the sauce pan and toss for a minute over high heat.",
    "Turn off the heat, add the basil torn by hand and a drizzle of raw oil. Serve with parmesan if you like."
   ]
  }
 },
 "pesto": {
  "it": {
   "ing": [
    "320 g di trofie o trenette",
    "50 g di basilico genovese (foglie)",
    "60 g di parmigiano grattugiato",
    "30 g di pecorino grattugiato",
    "30 g di pinoli",
    "1 spicchio d'aglio",
    "100 ml di olio extravergine d'oliva",
    "Qualche grano di sale grosso"
   ],
   "steps": [
    "Lava e asciuga con delicatezza le foglie di basilico, senza schiacciarle.",
    "Nel mortaio pesta l'aglio con il sale grosso, poi aggiungi il basilico poco alla volta, ruotando il pestello contro le pareti.",
    "Aggiungi i pinoli e pestali finché diventano una crema.",
    "Incorpora parmigiano e pecorino, poi versa l'olio a filo mescolando. Con il frullatore usa impulsi brevi e lame fredde, perché il basilico non deve scaldarsi.",
    "Cuoci la pasta in acqua salata e tieni da parte un mestolo d'acqua di cottura.",
    "Condisci la pasta fuori dal fuoco con il pesto, allungando con un po' d'acqua di cottura per renderlo cremoso. Il pesto non va mai cotto."
   ]
  },
  "en": {
   "ing": [
    "320 g trofie or trenette",
    "50 g Genoese basil leaves",
    "60 g grated parmesan",
    "30 g grated pecorino",
    "30 g pine nuts",
    "1 garlic clove",
    "100 ml extra virgin olive oil",
    "A few grains of coarse salt"
   ],
   "steps": [
    "Wash the basil and pat it dry gently, without crushing it.",
    "In a mortar, pound the garlic with the coarse salt, then add the basil a little at a time, turning the pestle against the sides.",
    "Add the pine nuts and pound them into a cream.",
    "Stir in the parmesan and pecorino, then drizzle in the oil while mixing. With a blender, use short pulses and cold blades: the basil must not get warm.",
    "Cook the pasta in salted water and keep a ladle of the cooking water.",
    "Dress the pasta off the heat with the pesto, loosening it with a little cooking water. Pesto is never cooked."
   ]
  }
 },
 "carbonara": {
  "it": {
   "ing": [
    "320 g di spaghetti o rigatoni",
    "150 g di guanciale",
    "4 tuorli e 1 uovo intero",
    "80 g di pecorino romano grattugiato",
    "Pepe nero macinato al momento",
    "Sale per l'acqua"
   ],
   "steps": [
    "Taglia il guanciale a listarelle e rosolalo in padella senza olio, a fuoco medio, finché diventa croccante. Spegni e tieni da parte il grasso.",
    "In una ciotola sbatti tuorli e uovo con il pecorino e tanto pepe, fino a ottenere una crema densa.",
    "Cuoci la pasta in acqua poco salata, perché guanciale e pecorino sono già saporiti.",
    "Scola la pasta al dente e versala nella padella del guanciale, fuori dal fuoco. Mescola per insaporirla.",
    "Aggiungi la crema di uova e un paio di cucchiai d'acqua di cottura, mescolando velocemente. Il calore della pasta deve addensare le uova senza farle diventare una frittata.",
    "Servi subito con altro pecorino e pepe. Niente panna, niente aglio, niente cipolla."
   ]
  },
  "en": {
   "ing": [
    "320 g spaghetti or rigatoni",
    "150 g guanciale",
    "4 egg yolks and 1 whole egg",
    "80 g grated pecorino romano",
    "Freshly ground black pepper",
    "Salt for the water"
   ],
   "steps": [
    "Cut the guanciale into strips and fry it in a pan without oil over medium heat until crisp. Turn off the heat and keep the fat.",
    "In a bowl, beat the yolks and the egg with the pecorino and plenty of pepper into a thick cream.",
    "Cook the pasta in lightly salted water: guanciale and pecorino are already salty.",
    "Drain the pasta al dente and tip it into the guanciale pan, off the heat. Toss to coat.",
    "Add the egg cream and a couple of spoons of cooking water, stirring fast. The heat of the pasta should thicken the eggs without scrambling them.",
    "Serve at once with more pecorino and pepper. No cream, no garlic, no onion."
   ]
  }
 },
 "amatriciana": {
  "it": {
   "ing": [
    "320 g di bucatini o spaghetti",
    "150 g di guanciale",
    "400 g di pomodori pelati (o 6 pomodori San Marzano)",
    "80 g di pecorino di Amatrice o romano grattugiato",
    "1 peperoncino piccolo",
    "1 cucchiaio d'olio (facoltativo)",
    "Un goccio di vino bianco secco",
    "Sale q.b."
   ],
   "steps": [
    "Taglia il guanciale a listarelle spesse e rosolalo in padella, con un filo d'olio se serve, insieme al peperoncino.",
    "Quando il grasso è trasparente e il guanciale dorato, sfuma con il vino bianco e lascialo evaporare.",
    "Togli il guanciale e tienilo da parte, così resta croccante.",
    "Nella stessa padella aggiungi i pomodori schiacciati con le mani, sala e cuoci a fuoco medio per 10–15 minuti.",
    "Cuoci la pasta al dente, poi rimetti il guanciale nel sugo.",
    "Scola la pasta nella padella, mescola fuori dal fuoco con il pecorino e servi con altro pecorino sopra."
   ]
  },
  "en": {
   "ing": [
    "320 g bucatini or spaghetti",
    "150 g guanciale",
    "400 g peeled tomatoes (or 6 San Marzano tomatoes)",
    "80 g grated pecorino from Amatrice or romano",
    "1 small chilli",
    "1 tbsp oil (optional)",
    "A splash of dry white wine",
    "Salt to taste"
   ],
   "steps": [
    "Cut the guanciale into thick strips and fry it in a pan, with a little oil if needed, together with the chilli.",
    "When the fat is clear and the guanciale golden, add the white wine and let it evaporate.",
    "Take the guanciale out and set it aside, so it stays crisp.",
    "In the same pan add the tomatoes crushed by hand, salt and cook over medium heat for 10–15 minutes.",
    "Cook the pasta al dente, then put the guanciale back into the sauce.",
    "Drain the pasta into the pan, toss off the heat with the pecorino and serve with more pecorino on top."
   ]
  }
 },
 "gricia": {
  "it": {
   "ing": [
    "320 g di rigatoni o mezze maniche",
    "150 g di guanciale",
    "100 g di pecorino romano grattugiato",
    "Pepe nero macinato al momento",
    "Sale per l'acqua"
   ],
   "steps": [
    "Taglia il guanciale a listarelle e rosolalo in padella senza olio, a fuoco medio-basso, finché il grasso si scioglie e la carne si dora.",
    "Spegni e aggiungi un mestolo d'acqua di cottura della pasta al grasso del guanciale, così diventa la base della salsa.",
    "Cuoci la pasta in acqua poco salata e scolala molto al dente.",
    "Finisci la cottura della pasta in padella con il guanciale, aggiungendo acqua di cottura se serve.",
    "Fuori dal fuoco mescola il pecorino con un po' d'acqua tiepida in una ciotola fino a ottenere una crema, poi versala sulla pasta.",
    "Mescola velocemente, aggiungi molto pepe e servi subito."
   ]
  },
  "en": {
   "ing": [
    "320 g rigatoni or mezze maniche",
    "150 g guanciale",
    "100 g grated pecorino romano",
    "Freshly ground black pepper",
    "Salt for the water"
   ],
   "steps": [
    "Cut the guanciale into strips and fry it without oil over medium-low heat until the fat melts and the meat turns golden.",
    "Turn off the heat and add a ladle of pasta water to the guanciale fat: it becomes the base of the sauce.",
    "Cook the pasta in lightly salted water and drain it very al dente.",
    "Finish cooking the pasta in the pan with the guanciale, adding cooking water if needed.",
    "Off the heat, mix the pecorino with a little warm water in a bowl into a cream, then pour it over the pasta.",
    "Toss quickly, add plenty of pepper and serve at once."
   ]
  }
 },
 "ragu": {
  "it": {
   "ing": [
    "400 g di tagliatelle all'uovo",
    "300 g di carne macinata di manzo",
    "150 g di carne macinata di maiale (o pancetta tritata)",
    "1 carota, 1 costa di sedano, 1 cipolla",
    "400 g di passata di pomodoro",
    "1 bicchiere di vino rosso o bianco",
    "1 bicchiere di latte",
    "3 cucchiai d'olio, sale e pepe"
   ],
   "steps": [
    "Trita finemente carota, sedano e cipolla e falli soffriggere nell'olio a fuoco dolce per 10 minuti.",
    "Aggiungi la carne e rosolala a fuoco vivace, sgranandola con il cucchiaio, finché perde il colore rosa.",
    "Sfuma con il vino e lascialo evaporare.",
    "Aggiungi la passata, sala, pepa e abbassa la fiamma al minimo.",
    "Cuoci con il coperchio socchiuso per almeno 2 ore, aggiungendo il latte poco alla volta e un po' d'acqua calda se si asciuga troppo.",
    "Cuoci le tagliatelle in acqua salata, scolale e condiscile con il ragù e parmigiano grattugiato."
   ]
  },
  "en": {
   "ing": [
    "400 g egg tagliatelle",
    "300 g minced beef",
    "150 g minced pork (or chopped pancetta)",
    "1 carrot, 1 celery stick, 1 onion",
    "400 g tomato passata",
    "1 glass of red or white wine",
    "1 glass of milk",
    "3 tbsp oil, salt and pepper"
   ],
   "steps": [
    "Chop carrot, celery and onion finely and fry them gently in the oil for 10 minutes.",
    "Add the meat and brown it over high heat, breaking it up with the spoon, until it is no longer pink.",
    "Pour in the wine and let it evaporate.",
    "Add the passata, salt and pepper, and turn the heat down to the minimum.",
    "Cook with the lid ajar for at least 2 hours, adding the milk a little at a time and some hot water if it dries out.",
    "Cook the tagliatelle in salted water, drain and dress them with the ragù and grated parmesan."
   ]
  }
 },
 "lasagne": {
  "it": {
   "ing": [
    "12 sfoglie di pasta all'uovo per lasagne",
    "Ragù preparato con la ricetta della pasta al ragù (circa 800 g)",
    "Per la besciamella: 1 litro di latte, 80 g di burro, 80 g di farina, noce moscata, sale",
    "120 g di parmigiano grattugiato",
    "Una noce di burro per la teglia"
   ],
   "steps": [
    "Prepara il ragù come nella ricetta della pasta al ragù e tienilo bello denso.",
    "Per la besciamella, sciogli il burro, aggiungi la farina e mescola per un minuto. Versa il latte caldo poco alla volta mescolando con la frusta, poi cuoci finché si addensa. Aggiungi sale e noce moscata.",
    "Se le sfoglie non sono precotte, sbollentale un minuto in acqua salata e stendile su un canovaccio.",
    "Imburra una teglia e stendi sul fondo un velo di ragù e besciamella.",
    "Alterna strati di sfoglia, ragù, besciamella e parmigiano, fino a 5–6 strati. Chiudi con besciamella, ragù e molto parmigiano.",
    "Cuoci in forno a 180 °C per 35–40 minuti, finché la superficie è dorata. Lascia riposare 10 minuti prima di tagliare."
   ]
  },
  "en": {
   "ing": [
    "12 egg lasagne sheets",
    "Ragù made with the pasta al ragù recipe (about 800 g)",
    "For the béchamel: 1 litre milk, 80 g butter, 80 g flour, nutmeg, salt",
    "120 g grated parmesan",
    "A knob of butter for the dish"
   ],
   "steps": [
    "Make the ragù as in the pasta al ragù recipe and keep it nice and thick.",
    "For the béchamel, melt the butter, add the flour and stir for a minute. Pour in the warm milk a little at a time, whisking, then cook until thick. Add salt and nutmeg.",
    "If the sheets are not pre-cooked, blanch them for a minute in salted water and lay them on a cloth.",
    "Butter a baking dish and spread a thin layer of ragù and béchamel on the bottom.",
    "Alternate layers of pasta, ragù, béchamel and parmesan, 5–6 layers in all. Finish with béchamel, ragù and plenty of parmesan.",
    "Bake at 180 °C for 35–40 minutes, until the top is golden. Let it rest 10 minutes before cutting."
   ]
  }
 },
 "tiramisu": {
  "it": {
   "ing": [
    "300 g di savoiardi",
    "500 g di mascarpone",
    "4 uova freschissime",
    "100 g di zucchero",
    "300 ml di caffè espresso, freddo",
    "Cacao amaro in polvere"
   ],
   "steps": [
    "Prepara il caffè e lascialo raffreddare del tutto.",
    "Separa tuorli e albumi. Monta i tuorli con lo zucchero finché sono chiari e spumosi.",
    "Aggiungi il mascarpone ai tuorli e mescola fino a ottenere una crema liscia.",
    "Monta gli albumi a neve ferma e uniscili alla crema poco alla volta, con movimenti dal basso verso l'alto.",
    "Inzuppa velocemente i savoiardi nel caffè e disponili in uno strato nella pirofila. Coprili con metà della crema, poi fai un secondo strato di savoiardi e il resto della crema.",
    "Copri e lascia in frigorifero almeno 6 ore, meglio una notte. Prima di servire spolvera con il cacao."
   ]
  },
  "en": {
   "ing": [
    "300 g ladyfingers (savoiardi)",
    "500 g mascarpone",
    "4 very fresh eggs",
    "100 g sugar",
    "300 ml espresso, cold",
    "Unsweetened cocoa powder"
   ],
   "steps": [
    "Make the coffee and let it cool completely.",
    "Separate yolks and whites. Whisk the yolks with the sugar until pale and fluffy.",
    "Add the mascarpone to the yolks and mix into a smooth cream.",
    "Whisk the whites to stiff peaks and fold them into the cream a little at a time, from the bottom up.",
    "Dip the ladyfingers quickly in the coffee and lay one layer in the dish. Cover with half the cream, then make a second layer of ladyfingers and the rest of the cream.",
    "Cover and chill for at least 6 hours, better overnight. Dust with cocoa just before serving."
   ]
  }
 },
 "panzerotto": {
  "it": {
   "ing": [
    "500 g di farina 0 (o metà 0 e metà semola)",
    "300 ml di acqua tiepida",
    "7 g di lievito di birra secco (o 15 g fresco)",
    "1 cucchiaino di zucchero, 10 g di sale, 2 cucchiai d'olio",
    "250 g di mozzarella ben sgocciolata",
    "200 g di pomodori pelati o passata densa",
    "Origano, sale, olio",
    "Olio di semi di arachide per friggere"
   ],
   "steps": [
    "Sciogli il lievito e lo zucchero nell'acqua tiepida. Impasta con la farina, aggiungi l'olio e per ultimo il sale, finché l'impasto è liscio.",
    "Copri e lascia lievitare in un posto tiepido per circa 2 ore, finché raddoppia.",
    "Taglia la mozzarella a cubetti e lasciala scolare. Condisci il pomodoro con sale, origano e un filo d'olio: deve essere asciutto, non acquoso.",
    "Dividi l'impasto in palline da circa 70 g e stendile in dischi sottili.",
    "Metti al centro un cucchiaio di pomodoro e qualche cubetto di mozzarella, chiudi a mezzaluna e sigilla bene i bordi premendo con le dita o con una forchetta.",
    "Friggi in abbondante olio a 170–175 °C, pochi alla volta, girandoli finché sono dorati. Scolali su carta assorbente e mangiali caldi, attenzione al ripieno bollente."
   ]
  },
  "en": {
   "ing": [
    "500 g type 0 flour (or half 0, half semolina)",
    "300 ml warm water",
    "7 g dried yeast (or 15 g fresh)",
    "1 tsp sugar, 10 g salt, 2 tbsp oil",
    "250 g mozzarella, well drained",
    "200 g peeled tomatoes or thick passata",
    "Oregano, salt, oil",
    "Peanut oil for frying"
   ],
   "steps": [
    "Dissolve the yeast and the sugar in the warm water. Knead with the flour, add the oil and finally the salt, until the dough is smooth.",
    "Cover and let it rise somewhere warm for about 2 hours, until doubled.",
    "Dice the mozzarella and let it drain. Season the tomato with salt, oregano and a little oil: it must be dry, not watery.",
    "Divide the dough into balls of about 70 g and roll them into thin discs.",
    "Put a spoon of tomato and a few cubes of mozzarella in the middle, fold into a half moon and seal the edges well with your fingers or a fork.",
    "Fry a few at a time in plenty of oil at 170–175 °C, turning them until golden. Drain on paper and eat them hot: careful, the filling is scalding."
   ]
  }
 },
 "focaccia": {
  "it": {
   "ing": [
    "500 g di farina (metà 0 e metà semola rimacinata)",
    "1 patata media lessa (circa 150 g)",
    "350 ml di acqua tiepida",
    "7 g di lievito di birra secco (o 15 g fresco)",
    "1 cucchiaino di zucchero, 12 g di sale",
    "300 g di pomodorini",
    "Una manciata di olive nere",
    "Origano, sale grosso e abbondante olio extravergine d'oliva"
   ],
   "steps": [
    "Lessa la patata, sbucciala e schiacciala fino a ottenere una purea senza grumi.",
    "Sciogli il lievito e lo zucchero nell'acqua tiepida. Impasta con le farine e la patata, poi aggiungi il sale e due cucchiai d'olio. L'impasto deve essere morbido e appiccicoso.",
    "Copri e lascia lievitare in un posto tiepido per circa 2 ore, finché raddoppia.",
    "Ungi bene una teglia tonda con 4–5 cucchiai d'olio e stendi l'impasto con le dita unte, senza schiacciarlo troppo. Lascialo riposare altri 30 minuti.",
    "Premi i pomodorini tagliati a metà nell'impasto, con la parte tagliata verso l'alto. Aggiungi le olive, l'origano, un pizzico di sale grosso e un altro filo d'olio, che deve raccogliersi nelle fossette.",
    "Cuoci in forno caldo a 230 °C, nella parte bassa, per 20–25 minuti, finché il fondo è croccante e la superficie dorata. Falla intiepidire un poco prima di tagliarla."
   ]
  },
  "en": {
   "ing": [
    "500 g flour (half type 0, half fine durum semolina)",
    "1 medium boiled potato (about 150 g)",
    "350 ml warm water",
    "7 g dried yeast (or 15 g fresh)",
    "1 tsp sugar, 12 g salt",
    "300 g cherry tomatoes",
    "A handful of black olives",
    "Oregano, coarse salt and plenty of extra virgin olive oil"
   ],
   "steps": [
    "Boil the potato, peel it and mash it into a smooth purée.",
    "Dissolve the yeast and the sugar in the warm water. Knead with the flours and the potato, then add the salt and two spoons of oil. The dough should be soft and sticky.",
    "Cover and let it rise somewhere warm for about 2 hours, until doubled.",
    "Oil a round tin well with 4–5 spoons of oil and spread the dough with oiled fingers, without pressing it too much. Let it rest another 30 minutes.",
    "Press the halved cherry tomatoes into the dough, cut side up. Add the olives, the oregano, a pinch of coarse salt and another drizzle of oil, which should pool in the dimples.",
    "Bake in a hot oven at 230 °C, on the lower shelf, for 20–25 minutes, until the bottom is crisp and the top golden. Let it cool a little before cutting."
   ]
  }
 }
}
PROVERBS = {
    "it": ["A tavola non s'invecchia.", "L'appetito vien mangiando.", "Chi va piano va sano e va lontano.", "Chi ben comincia è a metà dell'opera."],
    "en": ["At the table one never grows old.", "Appetite comes with eating.", "Slow and steady wins the race.", "Well begun is half done."],
}


class Eggs:
    def __init__(self, app, jar_image, dishes, colors):
        self.app, self.jar_image, self.dishes, self.c = app, jar_image, dishes, colors
        self.recipe = None

    def recipe_card(self, parent, query):
        """The recipe card for this search text, or None. The same dish stays while the text stays "nonna"."""
        if query.strip().lower() != "nonna":
            self.recipe = None
            return None
        if self.recipe is None:
            self.recipe = (random.choice(self.dishes), random.randrange(len(PROVERBS["en"])))
        dish, pv = self.recipe
        lang = "it" if i18n.get_lang() == "it" else "en"
        r = RECIPES[dish][lang]
        c = self.c
        card = ctk.CTkFrame(parent, fg_color=c["card"], border_width=2, border_color=c["primary"], corner_radius=16)
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(14, 4))
        img = self.jar_image(" ", None, dish)
        ctk.CTkLabel(head, image=ctk.CTkImage(img, size=(64, 80)), text="").pack(side="left")
        ctk.CTkLabel(head, text=t("dish_" + dish), font=("Inter", 22, "bold"), text_color=c["primary"]).pack(side="left", padx=14)
        wrap = 620

        def heading(text):
            ctk.CTkLabel(card, text=text.upper(), font=("Inter", 12, "bold"), text_color=c["text2"], anchor="w").pack(fill="x", padx=20, pady=(12, 2))
        heading(t("recipe_ing"))
        for x in r["ing"]:
            ctk.CTkLabel(card, text="•  " + x, text_color=c["text"], anchor="w", justify="left", wraplength=wrap).pack(fill="x", padx=26)
        heading(t("recipe_steps"))
        for n, x in enumerate(r["steps"], 1):
            ctk.CTkLabel(card, text=f"{n}.  {x}", text_color=c["text"], anchor="w", justify="left", wraplength=wrap).pack(fill="x", padx=26, pady=2)
        ctk.CTkLabel(card, text=f"“{PROVERBS[lang][pv]}”", font=("Inter", 13, "italic"), text_color=c["text2"]).pack(pady=(12, 14))
        card.nss_recipe = dish                                  # for tests
        return card
