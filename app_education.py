import streamlit as st
from groq import Groq, RateLimitError as GroqRateLimitError
from dotenv import load_dotenv
import os
import json
import re
import sqlite3
import time
from datetime import datetime, date
import pandas as pd

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    st.error("Clé API Groq manquante. Créez un fichier .env avec GROQ_API_KEY=votre_clé.")
    st.stop()

client = Groq(api_key=GROQ_API_KEY)
GROQ_MODEL = "llama-3.1-8b-instant"

DB_PATH      = "lumina_data.db"
PROF_PASSWORD = "prof2024"

MATIERES = [
    ("📐", "Mathématiques"),
    ("⚗️", "Physique-Chimie"),
    ("🌿", "SVT"),
    ("🗺️", "Histoire-Géo"),
    ("📖", "Français"),
    ("🇬🇧", "Anglais"),
    ("🇪🇸", "Espagnol"),
    ("💻", "Informatique"),
    ("🤔", "Philosophie"),
    ("💰", "Économie / SES"),
    ("✏️", "Autre"),
]

SCORE_EMOJI = {-1: "—", 0: "😕", 1: "😐", 2: "🙂", 3: "🌟"}

CLASSES = [
    "EB7",
    "EB8",
    "EB9",
    "ES1",
    "ES2 SE",
    "ES3",
    "Terminale SG",
    "Terminale SV",
    "Terminale S",
    "Première SG",
    "Première S",
    "Seconde",
]

CHAPITRES = {
    "Informatique": [
        "Lesson 1: Key Features of Functions",
        "Lesson 2: Parameters and Return Values",
        "Lesson 3: Loops — For and While",
        "Lesson 4: Conditional Statements",
        "Lesson 5: Lists and Arrays",
        "Lesson 6: Dictionaries and Sets",
        "Lesson 7: File Reading and Writing",
        "Lesson 8: Object-Oriented Programming",
        "Lesson 9: Sorting Algorithms",
        "Lesson 10: Databases and SQL",
    ],
    "Mathématiques": [
        "Chapitre 1 : Suites numériques",
        "Chapitre 2 : Continuité et limites",
        "Chapitre 3 : Dérivation",
        "Chapitre 4 : Intégration",
        "Chapitre 5 : Probabilités",
        "Chapitre 6 : Statistiques",
        "Chapitre 7 : Géométrie dans l'espace",
        "Chapitre 8 : Nombres complexes",
        "Chapitre 9 : Équations différentielles",
    ],
    "Physique-Chimie": [
        "Chapitre 1 : Ondes et lumière",
        "Chapitre 2 : Forces et mouvement",
        "Chapitre 3 : Énergie et conversions",
        "Chapitre 4 : Cinétique chimique",
        "Chapitre 5 : Équilibres chimiques",
        "Chapitre 6 : Électricité et circuits",
        "Chapitre 7 : Spectroscopie",
    ],
    "SVT": [
        "Chapitre 1 : Génétique et hérédité",
        "Chapitre 2 : Évolution et sélection naturelle",
        "Chapitre 3 : Immunologie",
        "Chapitre 4 : Neurosciences",
        "Chapitre 5 : Écosystèmes",
        "Chapitre 6 : Géologie",
        "Chapitre 7 : Biologie cellulaire",
    ],
    "Histoire-Géo": [
        "Chapitre 1 : La mondialisation",
        "Chapitre 2 : Les États-Unis",
        "Chapitre 3 : La France depuis 1945",
        "Chapitre 4 : Le Proche-Orient",
        "Chapitre 5 : Mémoires et histoire",
        "Chapitre 6 : Géopolitique mondiale",
    ],
    "Français": [
        "Séquence 1 : Le roman et le récit",
        "Séquence 2 : La poésie",
        "Séquence 3 : Le théâtre",
        "Séquence 4 : La littérature d'idées",
        "Méthode : Dissertation",
        "Méthode : Commentaire de texte",
        "Méthode : Oral EAF",
    ],
    "Anglais": [
        "Unit 1: Identity and Culture",
        "Unit 2: Science and Technology",
        "Unit 3: Environment and Ecology",
        "Unit 4: Politics and Society",
        "Unit 5: Arts and Literature",
        "Grammar: Tenses Review",
        "Grammar: Modal Verbs",
    ],
    "Espagnol": [
        "Unidad 1: Identidad y diversidad cultural",
        "Unidad 2: Ciencia e innovación",
        "Unidad 3: Sociedad y política",
        "Unidad 4: Arte y literatura",
        "Gramática: Los tiempos del pasado",
        "Gramática: El subjuntivo",
    ],
    "Philosophie": [
        "Leçon 1 : La conscience",
        "Leçon 2 : La liberté",
        "Leçon 3 : L'État et la société",
        "Leçon 4 : La raison et le réel",
        "Leçon 5 : La morale",
        "Leçon 6 : Le bonheur",
        "Méthodologie : La dissertation philosophique",
    ],
    "Économie / SES": [
        "Chapitre 1 : Croissance économique",
        "Chapitre 2 : Travail et emploi",
        "Chapitre 3 : Mondialisation",
        "Chapitre 4 : Justice sociale",
        "Chapitre 5 : Institutions politiques",
        "Chapitre 6 : Sociologie et stratification",
    ],
    "Autre": ["Chapitre libre"],
}

# ─── Chapitres spécifiques par classe (prioritaires sur CHAPITRES générique) ─
CHAPITRES_PAR_CLASSE = {
    "EB7": {
        "Mathématiques": [
            "Ch.1 : Nombres entiers naturels et opérations",
            "Ch.2 : Fractions et nombres décimaux",
            "Ch.3 : Proportionnalité et pourcentages",
            "Ch.4 : Expressions algébriques — initiation",
            "Ch.5 : Géométrie plane (triangles, quadrilatères)",
            "Ch.6 : Symétrie axiale",
            "Ch.7 : Périmètre, aire et volume",
            "Ch.8 : Statistiques élémentaires",
        ],
        "Sciences physiques": [
            "Ch.1 : La matière et ses états",
            "Ch.2 : Les mélanges",
            "Ch.3 : Introduction à l'électricité",
            "Ch.4 : La lumière et les ombres",
        ],
        "Français": [
            "Séquence 1 : La description",
            "Séquence 2 : Le récit",
            "Séquence 3 : L'argumentation simple",
        ],
        "Anglais": [
            "Unit 1: Greetings and Introductions",
            "Unit 2: My School and My Day",
            "Unit 3: Daily Routines",
            "Unit 4: Food and Health",
        ],
    },
    "EB8": {
        "Mathématiques": [
            "Ch.1 : Nombres relatifs",
            "Ch.2 : Développement et factorisation (identités remarquables)",
            "Ch.3 : Équations du 1er degré à une inconnue",
            "Ch.4 : Proportionnalité et fonctions affines",
            "Ch.5 : Théorème de Pythagore",
            "Ch.6 : Théorème de Thalès",
            "Ch.7 : Symétrie centrale et rotation",
            "Ch.8 : Introduction à la trigonométrie",
            "Ch.9 : Statistiques et probabilités élémentaires",
        ],
        "Sciences physiques": [
            "Ch.1 : Atomes et molécules",
            "Ch.2 : Les réactions chimiques",
            "Ch.3 : Électricité — circuits série et parallèle",
            "Ch.4 : Forces et mouvements",
        ],
        "Français": [
            "Séquence 1 : Le récit de voyage",
            "Séquence 2 : Le fait divers",
            "Séquence 3 : La lettre formelle",
        ],
        "Anglais": [
            "Unit 1: Environment",
            "Unit 2: Science and Technology",
            "Unit 3: Health and Sport",
            "Unit 4: Youth and Future",
        ],
    },
    "EB9": {
        "Mathématiques": [
            "Ch.1 : Calcul littéral et identités remarquables",
            "Ch.2 : Équations et inéquations du 1er degré",
            "Ch.3 : Systèmes d'équations du 1er degré à deux inconnues",
            "Ch.4 : Fonctions linéaires et affines",
            "Ch.5 : Théorème de Pythagore et réciproque",
            "Ch.6 : Théorème de Thalès et réciproque",
            "Ch.7 : Trigonométrie (sin, cos, tan)",
            "Ch.8 : Statistiques et probabilités",
        ],
        "Sciences physiques": [
            "Ch.1 : Dissolution et solutions",
            "Ch.2 : Transformations chimiques",
            "Ch.3 : Électricité — lois et mesures",
            "Ch.4 : Énergie mécanique",
        ],
        "Français": [
            "Séquence 1 : L'exposé oral et écrit",
            "Séquence 2 : Le discours argumentatif",
            "Séquence 3 : La nouvelle réaliste",
        ],
        "Anglais": [
            "Unit 1: Citizenship",
            "Unit 2: Globalization",
            "Unit 3: Traditions and Modernity",
            "Unit 4: Science and Progress",
        ],
    },
    "ES1": {
        "Mathématiques": [
            "Ch.1 : Ensembles et intervalles — valeur absolue",
            "Ch.2 : Équations et inéquations du 2nd degré",
            "Ch.3 : Fonctions — généralités (variations, parité, graphe)",
            "Ch.4 : Fonctions affines et carrées",
            "Ch.5 : Suites numériques — définitions et monotonie",
            "Ch.6 : Trigonométrie (cercle trigonométrique, radians)",
            "Ch.7 : Géométrie analytique (vecteurs, droites, cercles)",
            "Ch.8 : Statistiques et probabilités",
        ],
        "Sciences physiques": [
            "Ch.1 : Optique géométrique",
            "Ch.2 : Mécanique — forces et équilibre",
            "Ch.3 : Chimie — réactions et équations-bilans",
            "Ch.4 : Électrocinétique",
        ],
        "Français": [
            "Séquence 1 : L'argumentation",
            "Séquence 2 : Le texte explicatif",
            "Séquence 3 : La synthèse de documents",
        ],
        "Anglais": [
            "Unit 1: Education and Society",
            "Unit 2: Science and Ethics",
            "Unit 3: Environment and Development",
            "Unit 4: Culture and Identity",
        ],
    },
    "ES2 SE": {
        "Mathématiques": [
            "Ch.1 : Limites de fonctions",
            "Ch.2 : Continuité et dérivabilité",
            "Ch.3 : Étude de fonctions — dérivée et variations",
            "Ch.4 : Fonctions logarithme (ln)",
            "Ch.5 : Fonctions exponentielles (exp)",
            "Ch.6 : Primitives et calcul intégral",
            "Ch.7 : Suites arithmétiques et géométriques (approfondissement)",
            "Ch.8 : Probabilités — variable aléatoire et loi binomiale",
            "Ch.9 : Géométrie dans l'espace",
        ],
        "Sciences physiques": [
            "Ch.1 : Ondes mécaniques et lumineuses",
            "Ch.2 : Cinématique et dynamique",
            "Ch.3 : Thermodynamique",
            "Ch.4 : Électricité — RC, RL, RLC",
            "Ch.5 : Chimie organique — introduction",
        ],
        "Sciences naturelles": [
            "Ch.1 : Génétique — transmission héréditaire",
            "Ch.2 : Immunologie",
            "Ch.3 : Neurosciences et comportement",
            "Ch.4 : Écologie et biosphère",
        ],
        "Français": [
            "Séquence 1 : Le texte scientifique",
            "Séquence 2 : L'argumentation développée",
            "Séquence 3 : Le commentaire de texte",
        ],
        "Anglais": [
            "Unit 1: Technology and Innovation",
            "Unit 2: Health and Environment",
            "Unit 3: Society and Change",
            "Unit 4: Science and Ethics",
        ],
    },
    "ES3": {
        "Mathématiques": [
            "Ch.1 : Nombres complexes",
            "Ch.2 : Calcul intégral — primitives et intégrales définies",
            "Ch.3 : Intégration par parties — aires et volumes",
            "Ch.4 : Équations différentielles du 1er ordre",
            "Ch.5 : Suites — convergence et limites",
            "Ch.6 : Probabilités — loi normale et estimations",
            "Ch.7 : Géométrie dans l'espace — plans et droites",
            "Ch.8 : Combinatoire et dénombrement",
        ],
        "Sciences physiques": [
            "Ch.1 : Transformations nucléaires et radioactivité",
            "Ch.2 : Cinétique chimique",
            "Ch.3 : Électricité — régimes transitoires",
            "Ch.4 : Ondes — diffraction et interférence",
            "Ch.5 : Mécanique — mouvement et énergie",
        ],
        "Sciences naturelles": [
            "Ch.1 : Reproduction et génétique moléculaire",
            "Ch.2 : Expression du génome",
            "Ch.3 : Évolution et phylogénèse",
            "Ch.4 : Géologie — dynamique de la lithosphère",
        ],
        "Philosophie": [
            "Leçon 1 : La connaissance",
            "Leçon 2 : La vérité et la science",
            "Leçon 3 : La liberté et la responsabilité",
            "Leçon 4 : La morale et la politique",
        ],
        "Français": [
            "Séquence 1 : La dissertation",
            "Séquence 2 : Le commentaire de texte",
            "Séquence 3 : La synthèse de documents",
        ],
        "Anglais": [
            "Unit 1: Globalization and Identity",
            "Unit 2: Science and Responsibility",
            "Unit 3: Environment and the Future",
            "Unit 4: Democracy and Human Rights",
        ],
    },
}

# ─── Objectifs pédagogiques officiels par classe ─────────────────────────────
# Clé : OBJECTIFS_PAR_CLASSE[classe][matiere][chapitre] → liste d'objectifs
OBJECTIFS_PAR_CLASSE = {
    # ══════════════════════════════════════════════════════════════════
    # EB7 — 7ème Année de l'Enseignement de Base
    # ══════════════════════════════════════════════════════════════════
    "EB7": {
        "Mathématiques": {
            "Ch.1 : Nombres entiers naturels et opérations": [
                "Effectuer les quatre opérations sur les entiers naturels",
                "Appliquer les règles de priorité des opérations (parenthèses, ×, ÷ avant + et −)",
                "Utiliser les critères de divisibilité par 2, 3, 5, 9 et 10",
                "Trouver les diviseurs et les multiples d'un nombre",
                "Décomposer un nombre en facteurs premiers",
                "Calculer le PGCD et le PPCM de deux entiers",
            ],
            "Ch.2 : Fractions et nombres décimaux": [
                "Représenter et comparer des fractions (même dénominateur, dénominateurs différents)",
                "Simplifier une fraction pour la rendre irréductible",
                "Effectuer l'addition et la soustraction de fractions",
                "Effectuer la multiplication et la division de fractions",
                "Convertir une fraction en nombre décimal et inversement",
                "Résoudre des problèmes concrets faisant intervenir des fractions",
            ],
            "Ch.3 : Proportionnalité et pourcentages": [
                "Reconnaître une situation de proportionnalité",
                "Appliquer la règle de trois (produit en croix)",
                "Calculer un pourcentage d'une quantité donnée",
                "Calculer une augmentation ou une réduction en pourcentage",
                "Appliquer les pourcentages dans des contextes réels (remise, TVA, intérêts)",
            ],
            "Ch.4 : Expressions algébriques — initiation": [
                "Identifier les termes et les coefficients d'une expression algébrique",
                "Réduire une expression algébrique (regrouper les termes semblables)",
                "Calculer la valeur numérique d'une expression pour une valeur donnée de la variable",
                "Distinguer variable, constante et coefficient",
            ],
            "Ch.5 : Géométrie plane (triangles, quadrilatères)": [
                "Reconnaître et nommer les types de triangles (équilatéral, isocèle, rectangle, quelconque)",
                "Reconnaître et nommer les quadrilatères (carré, rectangle, losange, parallélogramme, trapèze)",
                "Calculer le périmètre d'un polygone",
                "Identifier et utiliser les propriétés des figures (angles, côtés)",
            ],
            "Ch.6 : Symétrie axiale": [
                "Définir et identifier un axe de symétrie d'une figure",
                "Construire le symétrique d'un point par rapport à un axe",
                "Construire le symétrique d'une figure par rapport à un axe",
                "Identifier tous les axes de symétrie d'une figure géométrique",
            ],
            "Ch.7 : Périmètre, aire et volume": [
                "Calculer l'aire d'un carré, d'un rectangle et d'un triangle",
                "Calculer l'aire d'un trapèze et d'un parallélogramme",
                "Calculer le volume d'un cube et d'un pavé droit",
                "Convertir les unités de longueur (m, dm, cm, mm)",
                "Convertir les unités d'aire (m², dm², cm²) et de volume (m³, L, dm³)",
            ],
            "Ch.8 : Statistiques élémentaires": [
                "Lire et construire un tableau de données statistiques",
                "Construire et interpréter un diagramme en barres",
                "Construire et interpréter un diagramme circulaire (camembert)",
                "Calculer la moyenne d'une série de données",
                "Interpréter des informations statistiques dans des contextes réels",
            ],
        },
    },
    # ══════════════════════════════════════════════════════════════════
    # EB8 — 8ème Année de l'Enseignement de Base
    # ══════════════════════════════════════════════════════════════════
    "EB8": {
        "Mathématiques": {
            "Ch.1 : Nombres relatifs": [
                "Représenter les nombres relatifs sur une droite graduée",
                "Comparer et ordonner des nombres relatifs",
                "Effectuer l'addition et la soustraction de nombres relatifs",
                "Effectuer la multiplication et la division de nombres relatifs",
                "Appliquer les règles des signes correctement",
            ],
            "Ch.2 : Développement et factorisation (identités remarquables)": [
                "Développer un produit d'expressions algébriques",
                "Appliquer l'identité remarquable (a + b)² = a² + 2ab + b²",
                "Appliquer l'identité remarquable (a − b)² = a² − 2ab + b²",
                "Appliquer l'identité remarquable (a + b)(a − b) = a² − b²",
                "Factoriser une expression par le facteur commun",
                "Factoriser en utilisant les identités remarquables",
            ],
            "Ch.3 : Équations du 1er degré à une inconnue": [
                "Résoudre une équation du 1er degré à une inconnue",
                "Vérifier et interpréter la solution d'une équation",
                "Résoudre une inéquation du 1er degré et représenter la solution sur la droite",
                "Mettre en équation un problème de la vie quotidienne et le résoudre",
            ],
            "Ch.4 : Proportionnalité et fonctions affines": [
                "Reconnaître et représenter une fonction affine y = ax + b",
                "Identifier la pente a et l'ordonnée à l'origine b",
                "Construire le graphe d'une fonction affine dans un repère",
                "Calculer l'image d'un réel et l'antécédent d'une valeur",
                "Appliquer les fonctions affines aux situations de proportionnalité directe",
            ],
            "Ch.5 : Théorème de Pythagore": [
                "Énoncer le théorème de Pythagore dans un triangle rectangle",
                "Calculer la longueur de l'hypoténuse",
                "Calculer la longueur d'un côté de l'angle droit",
                "Appliquer la réciproque pour reconnaître un triangle rectangle",
                "Résoudre des problèmes concrets (hauteur, distance) avec Pythagore",
            ],
            "Ch.6 : Théorème de Thalès": [
                "Énoncer le théorème de Thalès (droites parallèles et sécantes)",
                "Calculer une longueur inconnue en appliquant Thalès",
                "Appliquer la réciproque du théorème de Thalès",
                "Démontrer que deux droites sont parallèles avec la réciproque de Thalès",
            ],
            "Ch.7 : Symétrie centrale et rotation": [
                "Définir et construire le symétrique d'un point par rapport à un centre",
                "Construire le symétrique d'une figure par rapport à un centre",
                "Identifier les centres de symétrie d'une figure",
                "Définir et effectuer une rotation de centre O et d'angle α",
            ],
            "Ch.8 : Introduction à la trigonométrie": [
                "Définir le sinus, le cosinus et la tangente dans un triangle rectangle",
                "Calculer sin α, cos α, tan α pour un angle aigu donné",
                "Utiliser sin ou cos pour calculer un côté inconnu d'un triangle rectangle",
                "Utiliser arcsin ou arccos pour trouver un angle inconnu",
                "Appliquer la relation cos²α + sin²α = 1",
            ],
            "Ch.9 : Statistiques et probabilités élémentaires": [
                "Calculer la moyenne, la médiane et le mode d'une série statistique",
                "Construire et interpréter un diagramme statistique (barres, circulaire)",
                "Définir la notion de probabilité d'un événement élémentaire",
                "Calculer la probabilité d'événements simples (dé, pile/face, tirage)",
                "Distinguer événement certain, impossible et aléatoire",
            ],
        },
    },
    # ══════════════════════════════════════════════════════════════════
    # EB9 — 9ème Année de l'Enseignement de Base
    # ══════════════════════════════════════════════════════════════════
    "EB9": {
        "Mathématiques": {
            "Ch.1 : Calcul littéral et identités remarquables": [
                "Développer et réduire une expression algébrique",
                "Appliquer les trois identités remarquables du programme",
                "Factoriser une expression polynomiale par le facteur commun",
                "Factoriser en utilisant les identités remarquables",
                "Calculer la valeur numérique d'une expression littérale",
            ],
            "Ch.2 : Équations et inéquations du 1er degré": [
                "Résoudre une équation du 1er degré à une inconnue (ax + b = 0)",
                "Résoudre une inéquation du 1er degré et représenter la solution",
                "Mettre en équation un problème de la vie réelle et le résoudre",
                "Vérifier et interpréter la solution dans son contexte",
            ],
            "Ch.3 : Systèmes d'équations du 1er degré à deux inconnues": [
                "Résoudre un système par la méthode de substitution",
                "Résoudre un système par la méthode de combinaison (addition)",
                "Interpréter graphiquement la solution d'un système (point d'intersection)",
                "Modéliser un problème concret par un système d'équations",
            ],
            "Ch.4 : Fonctions linéaires et affines": [
                "Reconnaître et représenter graphiquement une fonction linéaire f(x) = ax",
                "Reconnaître et représenter graphiquement une fonction affine f(x) = ax + b",
                "Calculer l'image et l'antécédent d'une valeur",
                "Déterminer la pente d'une droite à partir de deux points",
                "Résoudre graphiquement f(x) = k et f(x) = g(x)",
            ],
            "Ch.5 : Théorème de Pythagore et réciproque": [
                "Appliquer le théorème de Pythagore pour calculer un côté",
                "Utiliser la réciproque pour reconnaître un triangle rectangle",
                "Calculer la distance entre deux points A et B dans un repère",
                "Résoudre des problèmes géométriques avec Pythagore",
            ],
            "Ch.6 : Théorème de Thalès et réciproque": [
                "Appliquer le théorème de Thalès pour calculer des longueurs",
                "Appliquer la réciproque pour démontrer que des droites sont parallèles",
                "Reconnaître les configurations de Thalès (papillon, triangle)",
                "Utiliser Thalès pour résoudre des problèmes de géométrie",
            ],
            "Ch.7 : Trigonométrie (sin, cos, tan)": [
                "Calculer sin α, cos α, tan α dans un triangle rectangle",
                "Utiliser la trigonométrie pour calculer un côté inconnu",
                "Utiliser arcsin, arccos, arctan pour trouver un angle inconnu",
                "Résoudre des problèmes de hauteur et de distance (site, visée)",
                "Appliquer la relation fondamentale cos²α + sin²α = 1",
            ],
            "Ch.8 : Statistiques et probabilités": [
                "Calculer la moyenne, la médiane, les quartiles Q1 et Q3",
                "Calculer l'étendue et interpréter la dispersion",
                "Construire et interpréter une boîte à moustaches simple",
                "Définir et calculer la probabilité d'un événement",
                "Utiliser un arbre de probabilités pour des expériences composées",
                "Distinguer fréquence observée et probabilité théorique",
            ],
        },
    },
    # ══════════════════════════════════════════════════════════════════
    # ES1 — 1ère Année Secondaire (Tronc commun)
    # ══════════════════════════════════════════════════════════════════
    "ES1": {
        "Mathématiques": {
            "Ch.1 : Ensembles et intervalles — valeur absolue": [
                "Définir et noter un intervalle de ℝ (ouvert, fermé, semi-ouvert)",
                "Calculer la valeur absolue |x| d'un nombre réel",
                "Résoudre une équation de la forme |x − a| = r",
                "Résoudre une inéquation de la forme |x − a| ≤ r ou |x − a| ≥ r",
                "Représenter graphiquement la solution sur une droite numérique",
            ],
            "Ch.2 : Équations et inéquations du 2nd degré": [
                "Calculer le discriminant Δ = b² − 4ac d'un trinôme",
                "Résoudre ax² + bx + c = 0 selon le signe de Δ",
                "Factoriser un trinôme du 2nd degré lorsque Δ > 0",
                "Étudier le signe d'un trinôme du 2nd degré (tableau de signes)",
                "Résoudre une inéquation du 2nd degré (ax² + bx + c ≥ 0)",
                "Appliquer les relations coefficients/racines (Viète) : x₁+x₂ = −b/a, x₁·x₂ = c/a",
            ],
            "Ch.3 : Fonctions — généralités (variations, parité, graphe)": [
                "Définir l'image f(x) et l'antécédent d'un réel par une fonction f",
                "Déterminer le domaine de définition Df d'une fonction",
                "Étudier et représenter les variations d'une fonction (tableau de variations)",
                "Déterminer la parité d'une fonction : paire si f(−x) = f(x), impaire si f(−x) = −f(x)",
                "Lire et interpréter le graphe représentatif d'une fonction",
                "Déterminer les extrema (maximum, minimum) d'une fonction sur un intervalle",
            ],
            "Ch.4 : Fonctions affines et carrées": [
                "Reconnaître et étudier les variations de f(x) = ax² + bx + c",
                "Identifier le sommet S(−b/2a ; f(−b/2a)) de la parabole",
                "Déterminer l'axe de symétrie x = −b/2a",
                "Résoudre graphiquement f(x) = k",
                "Dresser le tableau de variations complet de la fonction carrée",
            ],
            "Ch.5 : Suites numériques — définitions et monotonie": [
                "Définir une suite numérique (définition explicite ou par récurrence)",
                "Calculer les premiers termes d'une suite",
                "Étudier la monotonie d'une suite (croissante, décroissante, constante)",
                "Définir une suite arithmétique, calculer sa raison et son terme général uₙ = u₀ + n·r",
                "Définir une suite géométrique, calculer sa raison et son terme général uₙ = u₀ · qⁿ",
            ],
            "Ch.6 : Trigonométrie (cercle trigonométrique, radians)": [
                "Convertir des mesures d'angles entre degrés et radians",
                "Placer un angle orienté sur le cercle trigonométrique unitaire",
                "Calculer sin θ, cos θ, tan θ pour les valeurs remarquables (0, π/6, π/4, π/3, π/2)",
                "Appliquer les formules de symétrie : cos(−θ) = cos θ, sin(π−θ) = sin θ, etc.",
                "Résoudre les équations trigonométriques simples cos x = k ou sin x = k",
            ],
            "Ch.7 : Géométrie analytique (vecteurs, droites, cercles)": [
                "Calculer les coordonnées d'un vecteur AB⃗ et sa norme",
                "Déterminer l'équation d'une droite sous les formes y = ax + b et ax + by + c = 0",
                "Calculer la pente d'une droite et l'ordonnée à l'origine",
                "Étudier le parallélisme (pentes égales) et la perpendicularité (a₁·a₂ = −1)",
                "Déterminer l'équation cartésienne d'un cercle de centre Ω et de rayon R",
                "Calculer la distance entre deux points dans un repère orthonormé",
            ],
            "Ch.8 : Statistiques et probabilités": [
                "Calculer les indicateurs de position : moyenne, médiane, quartiles",
                "Calculer les indicateurs de dispersion : variance, écart-type",
                "Calculer des probabilités conditionnelles avec un arbre ou un tableau",
                "Définir une variable aléatoire discrète et sa loi de probabilité",
                "Calculer l'espérance mathématique E(X) d'une variable aléatoire simple",
            ],
        },
    },
    # ══════════════════════════════════════════════════════════════════
    # ES2 SE — 2ème Année Secondaire Sciences Expérimentales
    # ══════════════════════════════════════════════════════════════════
    "ES2 SE": {
        "Mathématiques": {
            "Ch.1 : Limites de fonctions": [
                "Calculer la limite d'une fonction en un point (limite finie ou infinie)",
                "Calculer la limite d'une fonction en ±∞",
                "Appliquer les théorèmes opératoires (somme, produit, quotient, composée)",
                "Lever les formes indéterminées (∞/∞, 0/0, ∞ − ∞)",
                "Identifier les asymptotes horizontales, verticales et obliques d'une courbe",
            ],
            "Ch.2 : Continuité et dérivabilité": [
                "Définir et vérifier la continuité d'une fonction en un point",
                "Appliquer le théorème des valeurs intermédiaires (TVI)",
                "Utiliser le TVI pour démontrer l'existence d'une solution",
                "Définir la dérivée f'(a) comme limite du taux d'accroissement",
                "Calculer la dérivée des fonctions usuelles (polynôme, x^n, 1/x, √x)",
            ],
            "Ch.3 : Étude de fonctions — dérivée et variations": [
                "Calculer la dérivée d'une somme, d'un produit, d'un quotient",
                "Calculer la dérivée d'une fonction composée (u∘v)' = v' · u'∘v",
                "Étudier le signe de f'(x) pour dresser le tableau de variations",
                "Déterminer les extrema locaux d'une fonction",
                "Rédiger une étude complète de fonction (domaine, limites, variations, graphe)",
                "Calculer l'équation de la tangente à une courbe en un point",
            ],
            "Ch.4 : Fonctions logarithme (ln)": [
                "Définir ln(x) comme primitive de 1/x sur ]0 ; +∞[",
                "Appliquer les propriétés algébriques : ln(ab) = ln a + ln b, ln(a/b) = ln a − ln b, ln(aⁿ) = n·ln a",
                "Calculer la dérivée : (ln x)' = 1/x et (ln u)' = u'/u",
                "Étudier les variations et le graphe de ln (domaine, limites, croissance)",
                "Résoudre des équations et inéquations logarithmiques",
                "Calculer les limites remarquables : lim(x→0⁺) x·ln x = 0, lim(x→+∞) ln x/x = 0",
            ],
            "Ch.5 : Fonctions exponentielles (exp)": [
                "Définir e^x comme réciproque de ln et comme solution de y' = y avec y(0) = 1",
                "Appliquer les propriétés : e^(a+b) = e^a · e^b, (e^a)ⁿ = e^(na), e^0 = 1",
                "Calculer la dérivée : (e^x)' = e^x et (e^u)' = u' · e^u",
                "Étudier les variations et le graphe de e^x (domaine, limites, croissance)",
                "Résoudre des équations et inéquations exponentielles",
                "Calculer les limites remarquables : lim(x→+∞) e^x/x^n = +∞, lim(x→-∞) x·e^x = 0",
            ],
            "Ch.6 : Primitives et calcul intégral": [
                "Reconnaître et calculer une primitive d'une fonction usuelle",
                "Calculer une intégrale définie ∫[a,b] f(x) dx à partir d'une primitive",
                "Appliquer la relation de Chasles et la linéarité de l'intégrale",
                "Calculer l'aire entre une courbe et l'axe des abscisses",
                "Calculer l'aire comprise entre deux courbes f et g sur [a, b]",
                "Calculer la valeur moyenne d'une fonction sur [a, b]",
            ],
            "Ch.7 : Suites arithmétiques et géométriques (approfondissement)": [
                "Calculer la somme des n premiers termes d'une suite arithmétique : Sₙ = n(u₁+uₙ)/2",
                "Calculer la somme des n premiers termes d'une suite géométrique : Sₙ = u₁(1−qⁿ)/(1−q)",
                "Déterminer la limite d'une suite géométrique selon |q| < 1, = 1 ou > 1",
                "Modéliser des problèmes financiers (intérêts composés, annuités) avec des suites",
                "Modéliser des phénomènes de croissance ou de décroissance biologiques",
            ],
            "Ch.8 : Probabilités — variable aléatoire et loi binomiale": [
                "Définir une variable aléatoire discrète X et sa loi de probabilité P(X = k)",
                "Calculer l'espérance E(X), la variance V(X) et l'écart-type σ(X)",
                "Reconnaître un schéma de Bernoulli et appliquer la loi binomiale B(n, p)",
                "Calculer P(X = k) = C(n,k) · pᵏ · (1−p)^(n−k)",
                "Calculer P(X ≤ k) et P(X ≥ k) avec la calculatrice ou par récurrence",
                "Interpréter l'espérance E(X) = np dans un contexte concret",
            ],
            "Ch.9 : Géométrie dans l'espace": [
                "Utiliser les coordonnées (x, y, z) dans un repère orthonormé de l'espace",
                "Calculer les coordonnées d'un vecteur AB⃗ et sa norme dans l'espace",
                "Déterminer l'équation cartésienne d'un plan ax + by + cz + d = 0",
                "Calculer le produit scalaire u⃗·v⃗ dans l'espace",
                "Étudier le parallélisme et la perpendicularité de droites et de plans",
                "Calculer la distance d'un point à un plan",
            ],
        },
    },
    # ══════════════════════════════════════════════════════════════════
    # ES3 — 3ème Année Secondaire
    # ══════════════════════════════════════════════════════════════════
    "ES3": {
        "Mathématiques": {
            "Ch.1 : Nombres complexes": [
                "Définir un nombre complexe z = a + ib et identifier a = Re(z) et b = Im(z)",
                "Effectuer les opérations algébriques (addition, multiplication, division) sur les complexes",
                "Calculer le conjugué z̄ = a − ib et le module |z| = √(a² + b²)",
                "Calculer l'argument arg(z) et passer à la forme trigonométrique z = r(cos θ + i sin θ)",
                "Passer à la forme exponentielle z = r·e^(iθ) (formule d'Euler)",
                "Appliquer la formule de Moivre : zⁿ = rⁿ(cos nθ + i sin nθ)",
                "Résoudre des équations du 2nd degré à discriminant négatif dans ℂ",
                "Interpréter géométriquement les complexes et les transformations dans le plan",
            ],
            "Ch.2 : Calcul intégral — primitives et intégrales définies": [
                "Calculer une primitive d'une fonction usuelle (polynôme, exp, ln, sin, cos)",
                "Calculer une intégrale définie ∫[a,b] f(x) dx",
                "Appliquer la linéarité et la relation de Chasles",
                "Calculer l'aire entre une courbe et l'axe des abscisses",
                "Calculer l'aire comprise entre deux courbes",
                "Calculer la valeur moyenne d'une fonction sur un intervalle",
            ],
            "Ch.3 : Intégration par parties — aires et volumes": [
                "Appliquer la formule d'intégration par parties : ∫u·v' = [u·v] − ∫u'·v",
                "Choisir judicieusement u et v' pour simplifier l'intégrale",
                "Calculer des intégrales complexes : ∫x·e^x, ∫x·ln x, ∫x·sin x, etc.",
                "Calculer le volume d'un solide de révolution par la méthode des tranches : V = π∫[a,b] f²(x)dx",
            ],
            "Ch.4 : Équations différentielles du 1er ordre": [
                "Reconnaître une équation différentielle du 1er ordre y' = f(x, y)",
                "Résoudre y' = ay : solution générale y = C·e^(ax)",
                "Résoudre y' + ay = b avec condition initiale y(x₀) = y₀",
                "Interpréter la solution dans un contexte physique (refroidissement, radioactivité)",
                "Modéliser une croissance ou décroissance exponentielle de population",
                "Résoudre des équations différentielles dans des contextes de SVT ou de chimie",
            ],
            "Ch.5 : Suites — convergence et limites": [
                "Définir la convergence d'une suite et calculer sa limite",
                "Appliquer les théorèmes de convergence (suite monotone bornée, gendarmes)",
                "Étudier la convergence d'une suite définie par récurrence uₙ₊₁ = f(uₙ)",
                "Calculer la limite d'une suite arithmético-géométrique",
                "Étudier la convergence d'une série géométrique ∑qⁿ",
            ],
            "Ch.6 : Probabilités — loi normale et estimations": [
                "Définir et utiliser la loi normale N(μ, σ²) et la loi normale centrée réduite N(0,1)",
                "Utiliser la table de la loi normale N(0,1) pour calculer P(Z ≤ z)",
                "Appliquer le théorème central limite pour approcher une loi binomiale",
                "Construire un intervalle de confiance au niveau 95 % pour une proportion",
                "Réaliser un test d'hypothèse simple (règle de décision)",
            ],
            "Ch.7 : Géométrie dans l'espace — plans et droites": [
                "Déterminer une représentation paramétrique d'une droite dans l'espace",
                "Déterminer l'équation cartésienne d'un plan avec un vecteur normal",
                "Calculer la distance d'un point à un plan : d = |ax₀+by₀+cz₀+d|/√(a²+b²+c²)",
                "Calculer le produit scalaire u⃗·v⃗ et l'angle entre deux vecteurs",
                "Étudier la position relative de deux plans (parallèles, sécants, confondus)",
                "Trouver le point d'intersection d'une droite et d'un plan",
            ],
            "Ch.8 : Combinatoire et dénombrement": [
                "Appliquer le principe multiplicatif de dénombrement",
                "Calculer le nombre de permutations de n éléments : n!",
                "Calculer le nombre d'arrangements : Aⁿₖ = n! / (n−k)!",
                "Calculer le nombre de combinaisons : Cⁿₖ = n! / (k!(n−k)!)",
                "Utiliser le triangle de Pascal pour calculer les coefficients binomiaux",
                "Appliquer la formule du binôme de Newton : (a+b)ⁿ = ∑Cⁿₖ·aᵏ·bⁿ⁻ᵏ",
            ],
        },
    },
    # ══════════════════════════════════════════════════════════════════
    # TERMINALE SG — Sciences Générales
    # ══════════════════════════════════════════════════════════════════
    "Terminale SG": {
        "Mathématiques": {
            "Chapitre 1 : Suites numériques": [
                "Calculer les premiers termes d'une suite définie par récurrence",
                "Reconnaître et caractériser une suite arithmétique (raison, terme général, somme)",
                "Reconnaître et caractériser une suite géométrique (raison, terme général, somme)",
                "Calculer la somme des n premiers termes d'une suite arithmétique",
                "Calculer la somme des n premiers termes d'une suite géométrique",
                "Déterminer le sens de variation d'une suite (croissante / décroissante)",
                "Déterminer la limite d'une suite (convergente ou divergente)",
                "Modéliser un problème de la vie réelle avec une suite numérique",
            ],
            "Chapitre 2 : Continuité et limites": [
                "Calculer la limite d'une fonction en un point ou en ±∞",
                "Appliquer les théorèmes opératoires sur les limites (somme, produit, quotient)",
                "Lever une forme indéterminée (∞−∞, 0/0, ∞/∞)",
                "Définir et identifier la continuité d'une fonction sur un intervalle",
                "Appliquer le théorème des valeurs intermédiaires (TVI)",
                "Utiliser le TVI pour démontrer l'existence d'une solution d'équation",
                "Interpréter graphiquement les asymptotes horizontales et verticales",
            ],
            "Chapitre 3 : Dérivation": [
                "Calculer la dérivée des fonctions usuelles (polynôme, exp, ln, sin, cos)",
                "Appliquer la règle de dérivation d'une somme et d'un produit",
                "Appliquer la règle de dérivation d'un quotient",
                "Calculer la dérivée d'une fonction composée u∘v",
                "Étudier le signe de la dérivée pour dresser le tableau de variations",
                "Déterminer les extrema locaux d'une fonction",
                "Résoudre des problèmes d'optimisation par la dérivation",
                "Calculer l'équation de la tangente à une courbe en un point donné",
            ],
            "Chapitre 4 : Intégration": [
                "Calculer une intégrale définie à partir d'une primitive connue",
                "Appliquer la linéarité de l'intégrale et la relation de Chasles",
                "Calculer l'aire entre une courbe et l'axe des abscisses",
                "Calculer l'aire comprise entre deux courbes",
                "Utiliser l'intégration par parties",
                "Calculer la valeur moyenne d'une fonction sur un intervalle [a,b]",
                "Appliquer l'intégrale à des problèmes de physique ou d'économie",
            ],
            "Chapitre 5 : Probabilités": [
                "Dénombrer à l'aide des permutations, arrangements et combinaisons",
                "Reconnaître et appliquer la loi binomiale B(n, p)",
                "Calculer l'espérance, la variance et l'écart-type d'une loi binomiale",
                "Utiliser la loi normale N(μ, σ) avec la table ou la calculatrice",
                "Appliquer l'intervalle de fluctuation et le théorème central limite",
                "Calculer une probabilité conditionnelle (formule de Bayes, arbre)",
                "Distinguer variable aléatoire discrète et continue",
            ],
            "Chapitre 6 : Statistiques": [
                "Calculer les indicateurs de tendance centrale (moyenne, médiane, mode)",
                "Calculer les indicateurs de dispersion (variance, écart-type, étendue)",
                "Réaliser et interpréter une série statistique à deux variables (nuage de points)",
                "Calculer le coefficient de corrélation linéaire r",
                "Déterminer la droite de régression par la méthode des moindres carrés",
                "Utiliser la droite de régression pour effectuer des prévisions",
            ],
            "Chapitre 7 : Géométrie dans l'espace": [
                "Placer et lire des coordonnées dans un repère orthonormé de l'espace",
                "Calculer les coordonnées d'un vecteur et sa norme dans l'espace",
                "Déterminer une représentation paramétrique d'une droite dans l'espace",
                "Déterminer l'équation cartésienne d'un plan (avec vecteur normal)",
                "Calculer le produit scalaire de deux vecteurs dans l'espace",
                "Étudier le parallélisme et la perpendicularité de droites et de plans",
                "Calculer la distance d'un point à un plan",
            ],
            "Chapitre 8 : Nombres complexes": [
                "Définir un nombre complexe et identifier sa partie réelle et imaginaire",
                "Effectuer les opérations algébriques sur les complexes (addition, multiplication, division)",
                "Calculer le module et l'argument d'un nombre complexe",
                "Passer de la forme algébrique à la forme trigonométrique et exponentielle",
                "Résoudre une équation du 2ᵉ degré à discriminant négatif dans ℂ",
                "Interpréter géométriquement les nombres complexes dans le plan complexe",
                "Appliquer les complexes à des problèmes de géométrie plane",
            ],
            "Chapitre 9 : Équations différentielles": [
                "Reconnaître et résoudre une équation différentielle du 1ᵉʳ ordre y' = ay",
                "Résoudre y' + ay = b avec condition initiale",
                "Interpréter la solution dans un contexte physique (refroidissement, radioactivité)",
                "Modéliser un phénomène de croissance ou décroissance exponentielle",
            ],
        },
    },
    # ══════════════════════════════════════════════════════════════════
    # TERMINALE SV — Sciences de la Vie
    # ══════════════════════════════════════════════════════════════════
    "Terminale SV": {
        "Mathématiques": {
            "Chapitre 1 : Suites numériques": [
                "Calculer les termes d'une suite arithmétique et géométrique",
                "Appliquer les suites à des modèles de croissance de populations biologiques",
                "Calculer la somme des n premiers termes d'une suite géométrique",
                "Modéliser une dynamique de population par une suite récurrente",
                "Déterminer la limite d'une suite convergente simple",
            ],
            "Chapitre 2 : Continuité et limites": [
                "Calculer la limite de e^x et ln(x) en ±∞",
                "Appliquer les théorèmes de comparaison pour les limites",
                "Utiliser le TVI pour justifier l'existence d'une solution d'équation",
                "Interpréter graphiquement les asymptotes d'une courbe",
                "Calculer les limites d'une fonction en un point d'annulation",
            ],
            "Chapitre 3 : Dérivation": [
                "Calculer la dérivée de la fonction exponentielle : (e^x)' = e^x et (e^(ax+b))' = a·e^(ax+b)",
                "Calculer la dérivée de la fonction logarithme : (ln x)' = 1/x et (ln u)' = u'/u",
                "Appliquer les règles de dérivation composée au contexte biologique",
                "Étudier les variations d'une fonction exponentielle ou logarithmique",
                "Dresser le tableau de variations complet et identifier les extrema",
                "Résoudre des problèmes d'optimisation en biologie (dosage, croissance)",
                "Interpréter la dérivée comme taux d'évolution instantané d'une quantité biologique",
            ],
            "Chapitre 4 : Intégration": [
                "Calculer l'intégrale d'une fonction exponentielle sur un intervalle",
                "Calculer l'intégrale d'une fonction de la forme u'/u (primitive = ln|u|)",
                "Calculer l'aire sous une courbe représentative (modèle biologique)",
                "Calculer la valeur moyenne d'une fonction sur [a, b]",
                "Appliquer l'intégrale à des modèles d'accumulation (dose absorbée, biomasse)",
            ],
            "Chapitre 5 : Probabilités": [
                "Définir une variable aléatoire discrète et sa loi de probabilité",
                "Calculer l'espérance mathématique E(X) d'une variable aléatoire discrète",
                "Calculer la variance V(X) et l'écart-type σ d'une variable aléatoire",
                "Reconnaître et appliquer la loi binomiale B(n, p)",
                "Calculer P(X = k), P(X ≤ k) et P(X ≥ k) avec la loi binomiale",
                "Interpréter l'espérance de la loi binomiale : E(X) = np",
                "Utiliser la loi normale pour approximer la loi binomiale",
                "Interpréter probabilités et statistiques dans un contexte médical ou biologique",
            ],
            "Chapitre 6 : Statistiques": [
                "Calculer les indicateurs de position : moyenne, médiane, quartiles Q1 et Q3",
                "Calculer la variance et l'écart-type d'une série statistique",
                "Construire et interpréter une boîte à moustaches (diagramme en boîte)",
                "Réaliser une régression linéaire et calculer le coefficient de corrélation r",
                "Utiliser la droite de régression pour faire des prévisions biologiques",
                "Interpréter des données épidémiologiques ou médicales à l'aide des statistiques",
            ],
            "Chapitre 7 : Géométrie dans l'espace": [
                "Calculer les coordonnées d'un vecteur dans l'espace et sa norme",
                "Appliquer les conditions de parallélisme et perpendicularité",
                "Calculer la distance entre deux points dans l'espace",
                "Résoudre des problèmes simples de géométrie dans l'espace",
            ],
            "Chapitre 8 : Nombres complexes": [
                "Identifier et manipuler la forme algébrique d'un nombre complexe",
                "Effectuer les opérations élémentaires sur les complexes",
                "Résoudre une équation du 2ᵉ degré à discriminant strictement négatif dans ℂ",
            ],
            "Chapitre 9 : Équations différentielles": [
                "Reconnaître une équation différentielle du 1ᵉʳ ordre",
                "Résoudre y' = ay avec condition initiale (modèle de croissance exponentielle)",
                "Résoudre y' + ay = b et interpréter la valeur d'équilibre",
                "Modéliser la croissance ou le déclin d'une population (loi de Malthus)",
                "Modéliser la diffusion d'un médicament dans l'organisme",
                "Modéliser une réaction enzymatique ou un phénomène de SVT",
            ],
        },
    },
}

# ─────────────────────────────────────────────────────────────────────────────
# Base de données
# ─────────────────────────────────────────────────────────────────────────────

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            horodatage        TEXT NOT NULL,
            nom_eleve         TEXT,
            matiere           TEXT,
            objectifs         TEXT,
            feedback_prof     TEXT,
            concept1          TEXT,
            concept2          TEXT,
            concept3          TEXT,
            qcm_score         INTEGER DEFAULT -1,
            approfondir1      TEXT,
            approfondir2      TEXT,
            notion_incomprise TEXT,
            devoir_genere     INTEGER DEFAULT 0
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS lexique (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            nom_eleve   TEXT,
            notion      TEXT,
            definition  TEXT DEFAULT '',
            matiere     TEXT,
            horodatage  TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS gamification (
            nom_eleve    TEXT PRIMARY KEY,
            xp           INTEGER DEFAULT 0,
            badges       TEXT    DEFAULT '',
            streak       INTEGER DEFAULT 0,
            derniere_date TEXT   DEFAULT ''
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS metacognition (
            id                       INTEGER PRIMARY KEY AUTOINCREMENT,
            horodatage               TEXT NOT NULL,
            nom_eleve                TEXT,
            matiere                  TEXT,
            chapitre                 TEXT,
            connaisances_anterieures TEXT DEFAULT '',
            strategies               TEXT DEFAULT '',
            aide                     TEXT DEFAULT '',
            difficultes              TEXT DEFAULT '',
            amelioration             TEXT DEFAULT '',
            confiance_avant          INTEGER DEFAULT 5,
            confiance_apres          INTEGER DEFAULT 5,
            analyse_ia               TEXT DEFAULT ''
        )
    """)
    conn.commit()
    conn.close()


def sauvegarder_session(data: dict) -> int:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute("""
        INSERT INTO sessions
        (horodatage, nom_eleve, matiere, objectifs, feedback_prof,
         concept1, concept2, concept3, qcm_score,
         approfondir1, approfondir2, notion_incomprise, devoir_genere)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M"),
        data.get("nom_eleve", "Anonyme"),
        data.get("matiere", ""),
        data.get("objectifs", ""),
        data.get("feedback_prof", ""),
        data.get("concept1", ""),
        data.get("concept2", ""),
        data.get("concept3", ""),
        data.get("qcm_score", -1),
        data.get("approfondir1", ""),
        data.get("approfondir2", ""),
        data.get("notion_incomprise", ""),
        1,
    ))
    session_id = cur.lastrowid
    conn.commit()
    conn.close()
    return session_id


def charger_sessions() -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM sessions ORDER BY horodatage DESC", conn)
    conn.close()
    return df


def charger_sessions_eleve(nom: str) -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(
        "SELECT * FROM sessions WHERE LOWER(nom_eleve)=LOWER(?) ORDER BY horodatage DESC",
        conn, params=(nom,)
    )
    conn.close()
    return df


# ─────────────────────────────────────────────────────────────────────────────
# Gamification
# ─────────────────────────────────────────────────────────────────────────────

BADGES_DEF = [
    ("🌱", "Premier Pas",    lambda s, _: len(s) >= 1),
    ("🎯", "Tireur d'élite", lambda s, _: any(r["qcm_score"] == 3 for _, r in s.iterrows())),
    ("📚", "Curieux",        lambda s, _: len(s) >= 5),
    ("🔥", "En Feu",         lambda _, streak: streak >= 3),
    ("🏆", "Champion",       lambda s, _: len(s) >= 10),
    ("💡", "Érudit",         lambda s, _: s["matiere"].nunique() >= 3),
]

XP_NIVEAU = [(0,"Débutant"),(100,"Apprenti"),(250,"Intermédiaire"),(500,"Avancé"),(1000,"Expert"),(2000,"Maître")]


def sauvegarder_lexique(nom: str, notion: str, matiere: str):
    if not notion.strip():
        return
    conn = sqlite3.connect(DB_PATH)
    existe = conn.execute(
        "SELECT 1 FROM lexique WHERE LOWER(nom_eleve)=LOWER(?) AND LOWER(notion)=LOWER(?)",
        (nom, notion)
    ).fetchone()
    if not existe:
        conn.execute(
            "INSERT INTO lexique (nom_eleve, notion, definition, matiere, horodatage) VALUES (?,?,?,?,?)",
            (nom, notion, "", matiere, datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
        conn.commit()
    conn.close()


def sauvegarder_definition(notion_id: int, definition: str):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("UPDATE lexique SET definition=? WHERE id=?", (definition, notion_id))
    conn.commit()
    conn.close()


def charger_lexique(nom: str) -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(
        "SELECT * FROM lexique WHERE LOWER(nom_eleve)=LOWER(?) ORDER BY horodatage DESC",
        conn, params=(nom,)
    )
    conn.close()
    return df


def sauvegarder_metacognition(data: dict) -> int:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute("""
        INSERT INTO metacognition
        (horodatage, nom_eleve, matiere, chapitre, connaisances_anterieures,
         strategies, aide, difficultes, amelioration, confiance_avant, confiance_apres, analyse_ia)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M"),
        data.get("nom_eleve", "Anonyme"),
        data.get("matiere", ""),
        data.get("chapitre", ""),
        data.get("connaisances_anterieures", ""),
        data.get("strategies", ""),
        data.get("aide", ""),
        data.get("difficultes", ""),
        data.get("amelioration", ""),
        data.get("confiance_avant", 5),
        data.get("confiance_apres", 5),
        data.get("analyse_ia", ""),
    ))
    mid = cur.lastrowid
    conn.commit()
    conn.close()
    return mid


def charger_metacognition(nom: str) -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(
        "SELECT * FROM metacognition WHERE LOWER(nom_eleve)=LOWER(?) ORDER BY horodatage DESC",
        conn, params=(nom,)
    )
    conn.close()
    return df


def xp_pour_session(qcm_score: int) -> int:
    base = 10
    bonus = {3: 20, 2: 10, 1: 5}.get(qcm_score, 0)
    return base + bonus


def get_gamification(nom: str) -> dict:
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT * FROM gamification WHERE LOWER(nom_eleve)=LOWER(?)", (nom,)
    ).fetchone()
    conn.close()
    if row:
        return {"nom": row[0], "xp": row[1], "badges": row[2], "streak": row[3], "derniere_date": row[4]}
    return {"nom": nom, "xp": 0, "badges": "", "streak": 0, "derniere_date": ""}


def update_gamification(nom: str, xp_gagne: int, df_sessions: pd.DataFrame):
    today_str = date.today().isoformat()
    g = get_gamification(nom)

    # Calcul streak
    if g["derniere_date"] == (date.today() - pd.Timedelta(days=1)).isoformat():
        new_streak = g["streak"] + 1
    elif g["derniere_date"] == today_str:
        new_streak = g["streak"]
    else:
        new_streak = 1

    # Badges
    earned = set(g["badges"].split(",")) if g["badges"] else set()
    for emoji, name, condition in BADGES_DEF:
        badge_id = f"{emoji}{name}"
        if badge_id not in earned and condition(df_sessions, new_streak):
            earned.add(badge_id)
    badges_str = ",".join(b for b in earned if b)

    new_xp = g["xp"] + xp_gagne
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        INSERT INTO gamification (nom_eleve, xp, badges, streak, derniere_date)
        VALUES (?,?,?,?,?)
        ON CONFLICT(nom_eleve) DO UPDATE SET
            xp=excluded.xp, badges=excluded.badges,
            streak=excluded.streak, derniere_date=excluded.derniere_date
    """, (nom, new_xp, badges_str, new_streak, today_str))
    conn.commit()
    conn.close()
    return new_xp, list(earned), new_streak


def niveau_depuis_xp(xp: int) -> tuple:
    niveau = XP_NIVEAU[0]
    for seuil, nom_niv in XP_NIVEAU:
        if xp >= seuil:
            niveau = (seuil, nom_niv)
    idx = [s for s, _ in XP_NIVEAU].index(niveau[0])
    next_seuil = XP_NIVEAU[idx + 1][0] if idx + 1 < len(XP_NIVEAU) else niveau[0]
    progression = min(100, int((xp - niveau[0]) / max(1, next_seuil - niveau[0]) * 100))
    return niveau[1], progression, next_seuil


# ─────────────────────────────────────────────────────────────────────────────
# Révision espacée
# ─────────────────────────────────────────────────────────────────────────────

INTERVALLE_JOURS = {-1: 1, 0: 1, 1: 3, 2: 7, 3: 14}


def calculer_revisions(df: pd.DataFrame) -> list[dict]:
    """Retourne la liste des matières/notions à réviser avec leur date idéale."""
    revisions = []
    for _, row in df.iterrows():
        score    = row.get("qcm_score", -1)
        jours    = INTERVALLE_JOURS.get(score, 7)
        date_rev = pd.to_datetime(row["horodatage"]).date() + pd.Timedelta(days=jours)
        notion   = row.get("notion_incomprise", "").strip()
        revisions.append({
            "matiere":   row["matiere"],
            "objectifs": row.get("objectifs", "")[:60],
            "notion":    notion or "—",
            "score":     score,
            "date_rev":  date_rev,
            "urgence":   (date_rev - date.today()).days,
        })
    return sorted(revisions, key=lambda x: x["urgence"])


init_db()

# ─────────────────────────────────────────────────────────────────────────────
# Appels IA (Groq)
# ─────────────────────────────────────────────────────────────────────────────

MSG_PAUSE = (
    "Le coach IA a besoin d'une petite pause pour respirer ! 🧘‍♂️  "
    "Merci de patienter **30 secondes** avant de cliquer à nouveau."
)


class _RateLimitError(Exception):
    pass


def _appel_ia(prompt: str) -> str:
    """Appelle Groq, détecte les erreurs 429 et ajoute un délai anti-saturation."""
    try:
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
        )
        result = response.choices[0].message.content
        time.sleep(2)
        return result
    except GroqRateLimitError as exc:
        raise _RateLimitError() from exc
    except Exception as exc:
        msg = str(exc)
        if "429" in msg or "rate" in msg.lower() or "quota" in msg.lower():
            raise _RateLimitError() from exc
        raise


def generer_qcm(matiere: str, objectifs: str, concepts: list) -> dict:
    concepts_txt = "\n".join(f"- {c}" for c in concepts if c.strip())
    prompt = f"""Tu es un professeur expert en {matiere}.
L'élève a travaillé sur : {objectifs}.
Concepts retenus :
{concepts_txt}

Génère EXACTEMENT 3 questions QCM (une par concept).
Réponds UNIQUEMENT en JSON valide sans texte autour :
{{
  "questions": [
    {{
      "question": "...",
      "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
      "reponse_correcte": "A",
      "explication": "..."
    }}
  ]
}}"""
    raw = _appel_ia(prompt).strip()
    raw = re.sub(r"^```(?:json)?", "", raw).strip()
    raw = re.sub(r"```$", "", raw).strip()
    return json.loads(raw)


def expliquer_notion(matiere: str, notion: str, contexte: str) -> str:
    prompt = f"""Tu es un coach pédagogique bienveillant et expert en {matiere}.

L'élève n'a pas compris : « {notion} »
Il veut aussi approfondir : {contexte}

Explique avec clarté, bienveillance et des exemples concrets.
Utilise des analogies simples. Termine par un encouragement.
Réponds en Markdown propre (titres ##, listes à puces, **gras**)."""
    return _appel_ia(prompt)


def generer_devoir(matiere: str, objectifs: str, a_approfondir: str, notion_incomprise: str) -> str:
    prompt = f"""Tu es un professeur de {matiere} créant un devoir sur-mesure.

Séance : {objectifs}
À approfondir : {a_approfondir}
Notion non comprise : {notion_incomprise}

Crée un devoir avec :
1. 3 à 5 exercices progressifs (simple → complexe)
2. Conseils méthodologiques pour chaque exercice
3. Une ressource recommandée en conclusion

Format Markdown avec titres numérotés."""
    return _appel_ia(prompt)


def generer_bilan_journee(nom: str, sessions: list[dict]) -> str:
    lignes = "\n".join(
        f"- {s['matiere']} | Score QCM: {s['qcm_score']}/3 | "
        f"Notion incomprise: {s['notion_incomprise'] or 'aucune'}"
        for s in sessions
    )
    prompt = f"""Tu es un coach éducatif bienveillant.
L'élève {nom} a fait ces séances aujourd'hui :
{lignes}

Génère un bilan motivant de sa journée (3-4 phrases max) :
- Félicite ses points forts
- Identifie sa priorité de révision ce soir
- Termine par une phrase d'encouragement personnalisée
Réponds en français, ton chaleureux, Markdown simple."""
    return _appel_ia(prompt)


def evaluer_teach_back(matiere: str, notion: str, texte_eleve: str) -> dict:
    prompt = f"""Tu es un professeur expert en {matiere} qui évalue la compréhension d'un élève.

La notion à maîtriser : « {notion} »
Ce que l'élève a écrit : « {texte_eleve} »

Évalue son explication de façon bienveillante et précise.
Réponds UNIQUEMENT en JSON valide sans texte autour :
{{
  "score": 7,
  "emoji": "🙂",
  "points_corrects": "Ce que l'élève a bien compris...",
  "points_manquants": "Ce qui manque ou est imprécis...",
  "reformulation": "La formulation idéale et complète en 2-3 phrases.",
  "encouragement": "Message motivant personnalisé."
}}"""
    raw = _appel_ia(prompt).strip()
    raw = re.sub(r"^```(?:json)?", "", raw).strip()
    raw = re.sub(r"```$", "", raw).strip()
    return json.loads(raw)


def generer_definition(notion: str, matiere: str) -> str:
    prompt = f"""Tu es un professeur expert en {matiere}.
Donne une définition claire, précise et accessible de : « {notion} »
En 2-3 phrases maximum. Pas de Markdown, texte simple."""
    return _appel_ia(prompt).strip()


def generer_challenge(historique_concepts: list[dict]) -> dict:
    lignes = "\n".join(
        f"- [{c['matiere']}] {c['concept']}" for c in historique_concepts[:15]
    )
    prompt = f"""Tu es un professeur qui crée un quiz de révision surprise.
Voici les concepts appris par l'élève dans différentes matières :
{lignes}

Génère exactement 5 questions QCM variées sur ces concepts (mélange les matières).
Réponds UNIQUEMENT en JSON valide sans texte autour :
{{
  "questions": [
    {{
      "matiere": "...",
      "question": "...",
      "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
      "reponse_correcte": "A",
      "explication": "..."
    }}
  ]
}}"""
    raw = _appel_ia(prompt).strip()
    raw = re.sub(r"^```(?:json)?", "", raw).strip()
    raw = re.sub(r"```$", "", raw).strip()
    return json.loads(raw)


def generer_questions_bloom(matiere: str, objectif: str) -> dict:
    prompt = f"""Tu es un expert en pédagogie et en taxonomie de Bloom (version révisée).
Matière : {matiere} | Objectif : « {objectif} »

Génère EXACTEMENT 6 questions, une par niveau cognitif de Bloom.
Chaque question doit être précise, adaptée au niveau indiqué, et rédigée en français.
Réponds UNIQUEMENT en JSON valide :
{{
  "niveaux": [
    {{"niveau": "1. Mémoriser",   "emoji": "🔴", "verbe": "Rappelle",  "question": "..."}},
    {{"niveau": "2. Comprendre",  "emoji": "🟠", "verbe": "Explique",  "question": "..."}},
    {{"niveau": "3. Appliquer",   "emoji": "🟡", "verbe": "Résous",    "question": "..."}},
    {{"niveau": "4. Analyser",    "emoji": "🟢", "verbe": "Compare",   "question": "..."}},
    {{"niveau": "5. Évaluer",     "emoji": "🔵", "verbe": "Justifie",  "question": "..."}},
    {{"niveau": "6. Créer",       "emoji": "🟣", "verbe": "Invente",   "question": "..."}}
  ]
}}"""
    raw = _appel_ia(prompt).strip()
    raw = re.sub(r"^```(?:json)?", "", raw).strip()
    raw = re.sub(r"```$", "", raw).strip()
    return json.loads(raw)


def generer_carte_mentale(matiere: str, objectif: str, concepts: list[str]) -> str:
    concepts_txt = "\n".join(f"- {c}" for c in concepts if c.strip())
    prompt = f"""Tu es un expert en cartes mentales pédagogiques.
Matière : {matiere} | Objectif : {objectif}
Concepts abordés :
{concepts_txt}

Génère une carte mentale textuelle structurée en Markdown.
- Titre # = concept central
- ## = 3 à 4 branches principales
- Listes à puces = sous-idées (2-3 par branche)
- Utilise des emojis pour rendre la carte vivante.
La carte doit être claire, concise et visuellement lisible."""
    return _appel_ia(prompt)


def analyser_metacognition(matiere: str, objectif: str, connaisances: str,
                            strategies: str, aide: str, difficultes: str,
                            amelioration: str, conf_avant: int, conf_apres: int) -> dict:
    prompt = f"""Tu es un expert en métacognition et sciences de l'éducation.
Analyse la réflexion métacognitive de cet élève après sa séance de {matiere}.

Objectif de séance : {objectif}
Ce qu'il savait avant : {connaisances or "Non renseigné"}
Stratégies utilisées : {strategies or "Non renseigné"}
Ce qui l'a aidé : {aide or "Non renseigné"}
Difficultés rencontrées : {difficultes or "Non renseigné"}
Ce qu'il ferait différemment : {amelioration or "Non renseigné"}
Confiance avant : {conf_avant}/10 | Confiance après : {conf_apres}/10

Analyse de façon bienveillante, précise et actionnable.
Réponds UNIQUEMENT en JSON valide :
{{
  "profil_apprenant": "Type d'apprenant identifié (ex: visuel, stratégique, réflexif...)",
  "points_forts": "Ce que l'élève fait bien dans son apprentissage...",
  "strategies_a_renforcer": "1 ou 2 stratégies concrètes à développer pour cet élève",
  "conseil_cle": "1 conseil personnalisé et actionnable pour sa prochaine séance",
  "analyse_confiance": "Interprétation de l'évolution de confiance avant/après",
  "encouragement": "Message motivant et personnalisé (2 phrases max)"
}}"""
    raw = _appel_ia(prompt).strip()
    raw = re.sub(r"^```(?:json)?", "", raw).strip()
    raw = re.sub(r"```$", "", raw).strip()
    return json.loads(raw)


def diagnostiquer_erreur(matiere: str, objectif: str, score: int,
                          questions_ratees: list[str]) -> dict:
    questions_txt = "\n".join(f"- {q}" for q in questions_ratees) or "Non spécifié"
    prompt = f"""Tu es un expert pédagogique bienveillant en {matiere}.
L'élève a obtenu {score}/3 au QCM sur : {objectif}
Questions auxquelles il a répondu incorrectement :
{questions_txt}

Analyse les lacunes probables et propose une aide ciblée.
Réponds UNIQUEMENT en JSON valide :
{{
  "diagnostic": "Ce que l'élève n'a probablement pas compris (2-3 phrases)",
  "idees_recues": "Erreurs conceptuelles fréquentes sur ce sujet",
  "plan_remediation": "Plan de remédiation en 3 étapes concrètes et numérotées",
  "ressources": "Type d'exercices ou d'exemples recommandés pour combler les lacunes",
  "encouragement": "Message motivant et bienveillant (1 phrase)"
}}"""
    raw = _appel_ia(prompt).strip()
    raw = re.sub(r"^```(?:json)?", "", raw).strip()
    raw = re.sub(r"```$", "", raw).strip()
    return json.loads(raw)


def generer_flashcards(matiere: str, concepts: list[str]) -> list[dict]:
    concepts_txt = "\n".join(f"- {c}" for c in concepts if c.strip())
    prompt = f"""Tu es un professeur expert en {matiere}.
Crée exactement 5 flashcards de révision à partir de ces concepts :
{concepts_txt}

Réponds UNIQUEMENT en JSON valide sans texte autour :
{{
  "flashcards": [
    {{"recto": "Question courte et précise ?", "verso": "Réponse concise (1-2 phrases max)"}}
  ]
}}"""
    raw = _appel_ia(prompt).strip()
    raw = re.sub(r"^```(?:json)?", "", raw).strip()
    raw = re.sub(r"```$", "", raw).strip()
    return json.loads(raw).get("flashcards", [])


# ─────────────────────────────────────────────────────────────────────────────
# CSS
# ─────────────────────────────────────────────────────────────────────────────

CSS = """
<style>
/* ── Base ── */
[data-testid="stAppViewContainer"] {
    background: linear-gradient(160deg, #0d0b1e 0%, #130f30 60%, #0d1b2a 100%) !important;
    min-height: 100vh;
}
[data-testid="stSidebar"] {
    background: linear-gradient(180deg,#12103a,#0d0b1e) !important;
    border-right: 1px solid rgba(108,99,255,0.2) !important;
}
[data-testid="stSidebar"] * { color: #c4b5fd !important; }
[data-testid="stSidebar"] .stRadio label { font-size: .95rem !important; }
[data-testid="stSidebar"] hr { border-color: rgba(108,99,255,0.25) !important; }

/* ── Hero ── */
.hero {
    background: linear-gradient(135deg,#4f3ff0 0%,#2563eb 55%,#059669 100%);
    border-radius: 22px;
    padding: 2.8rem 2rem 2.2rem;
    text-align: center;
    margin-bottom: 2rem;
    box-shadow: 0 12px 40px rgba(79,63,240,0.4);
    position: relative;
    overflow: hidden;
}
.hero::before {
    content:"";
    position:absolute; inset:0;
    background: radial-gradient(ellipse at 30% 50%,rgba(255,255,255,0.08),transparent 60%);
}
.hero h1 { color:#fff; font-size:2.5rem; font-weight:900; margin:0; letter-spacing:-1.5px; text-shadow:0 2px 20px rgba(0,0,0,0.3); }
.hero p  { color:rgba(255,255,255,0.85); font-size:1.05rem; margin:.5rem 0 0; }

/* ── Cards ── */
.card {
    background: rgba(255,255,255,0.04);
    backdrop-filter: blur(20px);
    border: 1px solid rgba(255,255,255,0.09);
    border-radius: 18px;
    padding: 1.8rem 2rem;
    margin-bottom: 1.5rem;
    box-shadow: 0 4px 24px rgba(0,0,0,0.2);
    transition: border-color .3s, box-shadow .3s;
}
.card:hover { border-color: rgba(108,99,255,0.35); box-shadow: 0 6px 32px rgba(108,99,255,0.15); }
.card-title {
    display: flex; align-items: center; gap: 10px;
    font-size: 1.15rem; font-weight: 800; color: #a78bfa;
    margin-bottom: 1.2rem; letter-spacing: -.3px;
}

/* ── Progress bar ── */
.progress-bar { display:flex; gap:8px; margin-bottom:2rem; }
.progress-step {
    flex:1; height:5px; border-radius:10px;
    background: rgba(255,255,255,0.1);
    transition: background .5s;
}
.progress-step.done { background: linear-gradient(90deg,#4f3ff0,#2563eb); box-shadow:0 0 8px rgba(79,63,240,0.5); }

/* ── Step badge ── */
.step-badge {
    display:inline-flex; align-items:center; justify-content:center;
    width:30px; height:30px; border-radius:50%;
    background:linear-gradient(135deg,#4f3ff0,#2563eb);
    color:#fff; font-weight:900; font-size:.85rem;
    box-shadow:0 2px 10px rgba(79,63,240,0.5);
    flex-shrink:0;
}

/* ══ INPUTS — CORRECTION COULEURS ══ */
/* Fond sombre contrasté + texte blanc */
.stTextInput input {
    background-color: #1e1a3e !important;
    color: #f1f0ff !important;
    border: 1.5px solid #3730a3 !important;
    border-radius: 10px !important;
    padding: 0.55rem 0.9rem !important;
    font-size: .95rem !important;
    caret-color: #a78bfa !important;
    box-shadow: inset 0 1px 4px rgba(0,0,0,0.4) !important;
}
.stTextInput input::placeholder { color: #6b7280 !important; opacity: 1 !important; }
.stTextInput input:focus {
    border-color: #6c63ff !important;
    box-shadow: 0 0 0 3px rgba(108,99,255,0.25), inset 0 1px 4px rgba(0,0,0,0.4) !important;
    outline: none !important;
}
.stTextArea textarea {
    background-color: #1e1a3e !important;
    color: #f1f0ff !important;
    border: 1.5px solid #3730a3 !important;
    border-radius: 10px !important;
    font-size: .95rem !important;
    caret-color: #a78bfa !important;
    box-shadow: inset 0 1px 4px rgba(0,0,0,0.4) !important;
    resize: vertical !important;
}
.stTextArea textarea::placeholder { color: #6b7280 !important; opacity: 1 !important; }
.stTextArea textarea:focus {
    border-color: #6c63ff !important;
    box-shadow: 0 0 0 3px rgba(108,99,255,0.25), inset 0 1px 4px rgba(0,0,0,0.4) !important;
    outline: none !important;
}
/* Labels */
.stTextInput label, .stTextArea label,
[data-testid="stWidgetLabel"] p {
    color: #c4b5fd !important;
    font-weight: 700 !important;
    font-size: .9rem !important;
    margin-bottom: .3rem !important;
}
/* Password input */
.stTextInput [type="password"] {
    background-color: #1e1a3e !important;
    color: #f1f0ff !important;
    border: 1.5px solid #3730a3 !important;
    border-radius: 10px !important;
}

/* ── Boutons ── */
.stButton > button {
    border-radius: 12px !important;
    font-weight: 700 !important;
    transition: all .2s !important;
}
button[kind="primary"], .stButton > button[kind="primary"] {
    background: linear-gradient(135deg,#4f3ff0,#2563eb) !important;
    border: none !important;
    color: white !important;
    box-shadow: 0 4px 15px rgba(79,63,240,0.4) !important;
    padding: 0.55rem 1.5rem !important;
}
button[kind="primary"]:hover, .stButton > button[kind="primary"]:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 6px 22px rgba(79,63,240,0.6) !important;
}
.stButton > button[kind="secondary"] {
    background: rgba(255,255,255,0.06) !important;
    border: 1.5px solid rgba(255,255,255,0.15) !important;
    color: #c4b5fd !important;
    padding: 0.45rem 1rem !important;
}
.stButton > button[kind="secondary"]:hover {
    border-color: #6c63ff !important;
    background: rgba(108,99,255,0.15) !important;
    transform: translateY(-1px) !important;
}

/* ── QCM ── */
.qcm-q {
    background: rgba(79,63,240,0.12);
    border-left: 4px solid #4f3ff0;
    border-radius: 0 12px 12px 0;
    padding: 1rem 1.3rem;
    margin: .8rem 0 .4rem;
    color: #e0deff;
    font-weight: 700;
    font-size: .95rem;
}

/* Radio buttons */
[data-testid="stRadio"] label { color: #d1d5db !important; }
[data-testid="stRadio"] [data-testid="stMarkdownContainer"] p { color: #d1d5db !important; }

/* ── Score pill ── */
.spill {
    display:inline-block; padding:.45rem 1.4rem;
    border-radius:50px; font-weight:800; font-size:1.05rem;
    margin-top:.5rem;
}
.s-good { background:rgba(5,150,105,0.2); color:#34d399; border:1.5px solid #059669; }
.s-mid  { background:rgba(217,119,6,0.2);  color:#fbbf24; border:1.5px solid #d97706; }
.s-bad  { background:rgba(220,38,38,0.2);  color:#f87171; border:1.5px solid #dc2626; }

/* ── KPI card ── */
.kpi-card {
    text-align:center; padding:1.2rem .8rem;
    background:rgba(79,63,240,0.12);
    border-radius:16px; border:1px solid rgba(79,63,240,0.3);
    box-shadow:0 2px 12px rgba(79,63,240,0.1);
}
.kpi-icon  { font-size:1.9rem; margin-bottom:.3rem; }
.kpi-value { font-size:1.8rem; font-weight:900; color:#a78bfa; line-height:1; }
.kpi-label { font-size:.75rem; color:rgba(255,255,255,0.45); margin-top:.3rem; }

/* ── Subject card (dashboard élève) ── */
.subj-card {
    background: rgba(255,255,255,0.035);
    border: 1px solid rgba(255,255,255,0.09);
    border-radius: 16px;
    padding: 1.2rem 1.4rem;
    margin-bottom: 1rem;
    transition: border-color .3s;
}
.subj-card:hover { border-color: rgba(108,99,255,0.4); }
.subj-header { display:flex; align-items:center; gap:10px; font-size:1.1rem; font-weight:800; color:#c4b5fd; }
.subj-body   { margin-top:.8rem; font-size:.88rem; color:#94a3b8; line-height:1.7; }
.tag {
    display:inline-block; padding:.25rem .75rem; border-radius:20px;
    font-size:.78rem; font-weight:700; margin:.2rem .2rem 0 0;
}
.tag-green  { background:rgba(5,150,105,0.18); color:#34d399; border:1px solid rgba(5,150,105,0.4); }
.tag-yellow { background:rgba(217,119,6,0.18);  color:#fbbf24; border:1px solid rgba(217,119,6,0.4); }
.tag-red    { background:rgba(220,38,38,0.18);  color:#f87171; border:1px solid rgba(220,38,38,0.4); }
.tag-blue   { background:rgba(37,99,235,0.18);  color:#93c5fd; border:1px solid rgba(37,99,235,0.4); }

/* ── Timeline ── */
.timeline-dot {
    display:inline-block; width:10px; height:10px; border-radius:50%;
    background:linear-gradient(135deg,#4f3ff0,#2563eb);
    box-shadow:0 0 8px rgba(79,63,240,0.6);
    margin-right:8px;
}

/* ── Misc ── */
hr { border-color: rgba(255,255,255,0.07) !important; }
[data-testid="stDataFrame"] { border-radius:12px; overflow:hidden; }
.stSuccess, .stError, .stWarning, .stInfo {
    border-radius:12px !important;
}
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4 { color:#c4b5fd !important; }
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li { color:#cbd5e1 !important; }
.footer { text-align:center; color:rgba(255,255,255,0.2); font-size:.78rem; padding:1.5rem 0; }

/* ── XP Bar ── */
.xp-bar-wrap {
    background: rgba(255,255,255,0.08); border-radius:50px;
    height:12px; overflow:hidden; margin:.5rem 0;
}
.xp-bar-fill {
    height:100%; border-radius:50px;
    background: linear-gradient(90deg,#4f3ff0,#06d6a0);
    box-shadow: 0 0 10px rgba(6,214,160,0.4);
    transition: width .8s ease;
}
.badge-pill {
    display:inline-block; padding:.3rem .8rem; margin:.2rem;
    border-radius:50px; font-size:.82rem; font-weight:700;
    background:rgba(108,99,255,0.18); color:#c4b5fd;
    border:1px solid rgba(108,99,255,0.35);
}
.xp-gained {
    display:inline-block; padding:.4rem 1.2rem; border-radius:50px;
    background:rgba(6,214,160,0.15); color:#34d399;
    border:1px solid rgba(6,214,160,0.4); font-weight:800; font-size:1rem;
}
.niveau-label {
    font-size:.85rem; font-weight:700; color:#a78bfa;
}

/* ── Flashcards ── */
.fc-card {
    background: linear-gradient(135deg,rgba(79,63,240,0.2),rgba(37,99,235,0.15));
    border: 1.5px solid rgba(108,99,255,0.3);
    border-radius: 18px; padding: 2rem; text-align: center;
    min-height: 140px; display:flex; align-items:center;
    justify-content:center; cursor:pointer;
    transition: all .3s; margin-bottom:.8rem;
    box-shadow: 0 4px 20px rgba(79,63,240,0.15);
}
.fc-card:hover { border-color:#6c63ff; transform:translateY(-3px); box-shadow:0 8px 30px rgba(108,99,255,0.3); }
.fc-recto { font-size:1.1rem; font-weight:700; color:#e2e8f0; }
.fc-verso { font-size:1rem; color:#34d399; font-weight:600; }
.fc-num   { font-size:.75rem; color:rgba(255,255,255,0.35); margin-bottom:.5rem; }

/* ── Teach Back ── */
.tb-feedback {
    background: rgba(79,63,240,0.1);
    border: 1px solid rgba(108,99,255,0.3);
    border-radius: 16px; padding: 1.4rem 1.6rem; margin-top: .8rem;
}
.tb-score-ring {
    display:inline-flex; align-items:center; justify-content:center;
    width:72px; height:72px; border-radius:50%;
    background: conic-gradient(#6c63ff calc(var(--pct)*1%), rgba(255,255,255,0.08) 0);
    font-size:1.3rem; font-weight:900; color:#e2e8f0;
    box-shadow: 0 0 20px rgba(108,99,255,0.35);
    position:relative;
}
.tb-score-ring::before {
    content:""; position:absolute; inset:8px; border-radius:50%;
    background:#0d0b1e;
}
.tb-score-num { position:relative; z-index:1; }
.tb-label { font-size:.78rem; font-weight:700; text-transform:uppercase; letter-spacing:.8px; margin-bottom:.3rem; }

/* ── Lexique ── */
.lex-card {
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.09);
    border-radius: 16px; padding: 1.2rem 1.4rem;
    margin-bottom: .9rem; position:relative; overflow:hidden;
}
.lex-card::before {
    content:""; position:absolute; left:0; top:0; bottom:0;
    width:4px; background:linear-gradient(180deg,#4f3ff0,#06d6a0);
    border-radius:4px 0 0 4px;
}
.lex-notion { font-size:1.05rem; font-weight:800; color:#c4b5fd; margin-bottom:.4rem; }
.lex-def    { font-size:.9rem; color:#cbd5e1; line-height:1.6; }
.lex-meta   { font-size:.75rem; color:rgba(255,255,255,0.3); margin-top:.6rem; }

/* ── Carte de Maîtrise ── */
.mastery-grid { display:flex; flex-wrap:wrap; gap:10px; margin:.5rem 0; }
.mastery-item {
    flex:1; min-width:130px;
    background:rgba(255,255,255,0.04);
    border-radius:14px; padding:1rem;
    text-align:center; border:1px solid rgba(255,255,255,0.08);
    transition: border-color .3s;
}
.mastery-item:hover { border-color:rgba(108,99,255,0.4); }
.mastery-emoji { font-size:1.8rem; }
.mastery-mat   { font-size:.8rem; font-weight:700; color:#94a3b8; margin:.3rem 0 .5rem; }
.mastery-ring  {
    width:56px; height:56px; border-radius:50%; margin:0 auto .4rem;
    background: conic-gradient(var(--clr) calc(var(--pct)*1%), rgba(255,255,255,0.07) 0);
    display:flex; align-items:center; justify-content:center;
    font-size:.85rem; font-weight:800; color:white;
    position:relative;
}
.mastery-ring::before {
    content:""; position:absolute; inset:8px; border-radius:50%; background:#130f30;
}
.mastery-score { position:relative; z-index:1; }
.mastery-sessions { font-size:.72rem; color:rgba(255,255,255,0.3); }

/* ── Spaced repetition ── */
.rev-card {
    display:flex; align-items:center; gap:12px;
    background:rgba(255,255,255,0.03); border-radius:12px;
    padding:.9rem 1.1rem; margin:.5rem 0;
    border-left:4px solid #4f3ff0;
}
.rev-urgent { border-left-color:#f87171; }
.rev-soon   { border-left-color:#fbbf24; }
.rev-ok     { border-left-color:#34d399; }
.rev-date   { font-size:.78rem; font-weight:700; }
.rev-mat    { font-size:.9rem; font-weight:700; color:#c4b5fd; }
.rev-notion { font-size:.8rem; color:#94a3b8; }

/* ── Métacognition ── */
.bloom-card {
    border-radius: 14px; padding: 1rem 1.3rem; margin: .5rem 0;
    border-left: 5px solid; background: rgba(255,255,255,0.03);
    transition: transform .2s;
}
.bloom-card:hover { transform: translateX(4px); }
.bloom-level { font-size:.72rem; font-weight:800; text-transform:uppercase;
               letter-spacing:.8px; margin-bottom:.3rem; }
.bloom-q { font-size:.92rem; color:#e2e8f0; font-style:italic; line-height:1.5; }
.bloom-verb { font-size:.78rem; font-weight:700; padding:.2rem .6rem;
              border-radius:20px; margin-right:.5rem; background:rgba(255,255,255,0.07); }

.meta-section {
    background: rgba(139,92,246,0.07);
    border: 1px solid rgba(139,92,246,0.22);
    border-radius: 16px; padding: 1.3rem 1.5rem; margin-bottom: 1rem;
}
.kwl-grid { display:flex; gap:10px; flex-wrap:wrap; margin:.5rem 0; }
.kwl-col {
    flex:1; min-width:160px; background:rgba(255,255,255,0.03);
    border-radius:12px; padding:.9rem 1rem; border:1px solid rgba(255,255,255,0.08);
}
.kwl-head { font-size:.88rem; font-weight:800; margin-bottom:.5rem; }

.diag-card {
    background: rgba(239,68,68,0.07);
    border: 1px solid rgba(239,68,68,0.25);
    border-radius: 16px; padding: 1.3rem 1.5rem; margin-top: .8rem;
}
.diag-label { font-size:.75rem; font-weight:800; text-transform:uppercase;
              letter-spacing:.7px; margin-bottom:.3rem; }

.conf-bar-wrap { background:rgba(255,255,255,0.07); border-radius:50px;
                 height:10px; overflow:hidden; margin:.4rem 0; }
.conf-bar-fill { height:100%; border-radius:50px;
                 background:linear-gradient(90deg,#f87171,#fbbf24,#34d399);
                 transition:width .6s ease; }

.meta-history-entry {
    background: rgba(255,255,255,0.03); border-radius:12px;
    padding:.9rem 1.1rem; margin:.4rem 0;
    border-left: 3px solid #8b5cf6;
}
</style>
"""

def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Helpers HTML
# ─────────────────────────────────────────────────────────────────────────────

def hero(title: str, subtitle: str):
    st.markdown(f'<div class="hero"><h1>{title}</h1><p>{subtitle}</p></div>', unsafe_allow_html=True)


def card_open(title_html: str = ""):
    st.markdown(f'<div class="card">', unsafe_allow_html=True)
    if title_html:
        st.markdown(f'<div class="card-title">{title_html}</div>', unsafe_allow_html=True)


def card_close():
    st.markdown('</div>', unsafe_allow_html=True)


def badge(n: int) -> str:
    return f'<span class="step-badge">{n}</span>'


def kpi(icon, label, value):
    st.markdown(f"""
<div class="kpi-card">
  <div class="kpi-icon">{icon}</div>
  <div class="kpi-value">{value}</div>
  <div class="kpi-label">{label}</div>
</div>""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Page Élève
# ─────────────────────────────────────────────────────────────────────────────

def page_eleve():
    inject_css()
    hero("🎓 Lumina Education", "Ton carnet de bord intelligent — méthode 3-2-1")

    st.markdown("""
<div style="background:rgba(16,185,129,0.07);border:1px solid rgba(16,185,129,0.2);
border-radius:16px;padding:1rem 1.5rem;margin-bottom:1.2rem;text-align:center">
  <p style="color:#6ee7b7;font-size:1rem;margin:0;font-weight:500">
    🌿 Prends une grande inspiration… ✨ Chaque erreur est une chance d'apprendre.
    Tu es ici pour progresser, pas pour être parfait·e. 🧘‍♂️
  </p>
  <p style="color:rgba(255,255,255,0.4);font-size:.82rem;margin:.4rem 0 0">
    Complète cette fiche à ton rythme — il n'y a pas de mauvaise réponse.
  </p>
</div>
""", unsafe_allow_html=True)

    # Barre de progression 4 étapes
    step = st.session_state.get("step_done", 0)
    bar  = "".join(f'<div class="progress-step {"done" if i <= step else ""}"></div>' for i in range(1, 5))
    st.markdown(f'<div class="progress-bar">{bar}</div>', unsafe_allow_html=True)

    # ── ÉTAPE 1 ──────────────────────────────────────────────────────────────
    card_open(f'{badge(1)} 🌿 Bienvenue — Ta séance du jour')
    nom = st.text_input("👤 Ton prénom", placeholder="Ex : Sophie", key="nom_eleve")

    col_cl, col_mat = st.columns(2)
    with col_cl:
        classe = st.selectbox("🎓 Classe", CLASSES, key="classe_sel")
    with col_mat:
        matiere_idx = st.selectbox(
            "📚 Matière",
            range(len(MATIERES)),
            format_func=lambda i: f"{MATIERES[i][0]} {MATIERES[i][1]}",
            key="matiere_idx",
        )
    matiere = MATIERES[matiere_idx][1]

    feedback_prof = st.text_area(
        "💬 Feedback pour ton professeur",
        placeholder="Comment s'est passée la séance ? Rythme, explications, activités…",
        height=95, key="feedback_prof",
    )
    card_close()

    # ── ÉTAPE 2 ──────────────────────────────────────────────────────────────
    card_open(f'{badge(2)} ✨ Chapitre & Objectif du jour')
    chapitres_mat = (
        CHAPITRES_PAR_CLASSE.get(classe, {}).get(matiere)
        or CHAPITRES.get(matiere, ["Chapitre libre"])
    )
    chapitre = st.selectbox("📖 Chapitre du jour", chapitres_mat, key="chapitre_sel")

    # Objectifs officiels filtrés dynamiquement par classe + matière + chapitre
    objectifs_liste = (
        OBJECTIFS_PAR_CLASSE
        .get(classe, {})
        .get(matiere, {})
        .get(chapitre, [])
    )

    if objectifs_liste:
        objectif_sel = st.selectbox(
            "🎯 Sélectionne l'objectif principal de la séance :",
            objectifs_liste,
            key="objectif_sel",
        )
        st.markdown(
            f'<p style="color:rgba(255,255,255,0.35);font-size:.8rem;margin:.3rem 0 0">'
            f'✅ Objectif sélectionné pour <b style="color:#a78bfa">{classe}</b></p>',
            unsafe_allow_html=True,
        )
    else:
        objectif_sel = st.text_input(
            "🎯 Objectif de la séance",
            placeholder="Ex : Comprendre la dérivée d'une fonction composée…",
            key="objectif_libre",
        )
        if not objectifs_liste and classe in OBJECTIFS_PAR_CLASSE:
            st.caption("💡 Objectifs prédéfinis disponibles uniquement pour les matières configurées.")

    objectifs = f"[{classe}] {chapitre} — {objectif_sel}"
    card_close()

    # ── ÉTAPE 3 ──────────────────────────────────────────────────────────────
    card_open(f'{badge(3)} La méthode 3 — 2 — 1')

    st.markdown("""
<div style="background:rgba(5,150,105,0.1);border-left:3px solid #34d399;
border-radius:0 10px 10px 0;padding:.6rem 1.1rem;margin:.5rem 0 .8rem">
  <p style="color:#34d399;font-weight:800;font-size:1rem;margin:0">🟢 3 choses que j'ai apprises aujourd'hui</p>
  <p style="color:rgba(255,255,255,0.4);font-size:.8rem;margin:.2rem 0 0">Ces 3 concepts forment ta base de connaissances du jour. 🌿</p>
</div>""", unsafe_allow_html=True)
    c1 = st.text_input("Concept 1", placeholder="Ex : Une fonction réutilise du code", key="c1")
    c2 = st.text_input("Concept 2", placeholder="Ex : Le mot-clé def définit une fonction", key="c2")
    c3 = st.text_input("Concept 3", placeholder="Ex : Les paramètres transmettent des valeurs", key="c3")

    if st.button("🤖 Générer le QCM interactif", type="primary", key="btn_qcm"):
        if not all(x.strip() for x in [c1, c2, c3]):
            st.warning("Remplis les 3 concepts avant de générer le QCM.")
        elif not objectifs.strip():
            st.warning("Indique d'abord les objectifs (étape 2).")
        else:
            with st.spinner("Création du QCM par Llama 3…"):
                try:
                    qcm_data = generer_qcm(matiere, objectifs, [c1, c2, c3])
                    st.session_state.update({"qcm": qcm_data, "qcm_reponses": {}, "qcm_valide": False, "qcm_score": -1})
                    st.session_state["step_done"] = max(st.session_state.get("step_done", 0), 1)
                except _RateLimitError:
                    st.warning(MSG_PAUSE)
                except Exception as e:
                    st.error(f"Erreur QCM : {e}")

    if st.session_state.get("qcm"):
        st.markdown("---")
        st.markdown('<p style="color:#c4b5fd;font-weight:800;font-size:1rem">📋 QCM — Teste tes connaissances !</p>', unsafe_allow_html=True)
        for i, q in enumerate(st.session_state["qcm"].get("questions", [])):
            st.markdown(f'<div class="qcm-q">❓ Question {i+1} — {q["question"]}</div>', unsafe_allow_html=True)
            choix = st.radio(
                label=f"Q{i+1}", options=q["options"],
                key=f"qcm_q{i}", label_visibility="collapsed",
            )
            st.session_state["qcm_reponses"][i] = {
                "choix": choix[0] if choix else "",
                "correcte": q["reponse_correcte"],
                "explication": q.get("explication", ""),
            }
        if st.button("✅ Valider mes réponses", key="btn_valider_qcm"):
            st.session_state["qcm_valide"] = True

        if st.session_state.get("qcm_valide"):
            score = sum(1 for r in st.session_state["qcm_reponses"].values() if r["choix"] == r["correcte"])
            st.session_state["qcm_score"] = score
            for i, rep in st.session_state["qcm_reponses"].items():
                if rep["choix"] == rep["correcte"]:
                    st.success(f"Q{i+1} ✅ {rep['explication']}")
                else:
                    st.error(f"Q{i+1} ❌ Correcte : **{rep['correcte']}** — {rep['explication']}")
            css = "s-good" if score == 3 else ("s-mid" if score == 2 else "s-bad")
            st.markdown(f'<span class="spill {css}">🎯 Score : {score}/3  {SCORE_EMOJI[score]}</span>', unsafe_allow_html=True)

            # ── Diagnostic d'erreurs IA (score faible) ──────────────────────────
            if score < 2:
                st.markdown("<br>", unsafe_allow_html=True)
                questions_ratees = [
                    st.session_state["qcm"]["questions"][i]["question"]
                    for i, rep in st.session_state["qcm_reponses"].items()
                    if rep["choix"] != rep["correcte"]
                ]
                if st.button("🔍 Diagnostic pédagogique de mes erreurs", key="btn_diag", type="primary"):
                    with st.spinner("L'IA analyse tes lacunes spécifiques…"):
                        try:
                            diag = diagnostiquer_erreur(matiere, objectifs, score, questions_ratees)
                            st.session_state["diag_erreur"] = diag
                        except _RateLimitError:
                            st.warning(MSG_PAUSE)
                        except Exception as e:
                            st.error(f"Erreur diagnostic : {e}")

            if st.session_state.get("diag_erreur") and score < 2:
                d = st.session_state["diag_erreur"]
                st.markdown(f"""
<div class="diag-card">
  <p style="color:#fca5a5;font-weight:800;font-size:1rem;margin:0 0 .8rem">🔍 Diagnostic pédagogique personnalisé</p>
  <div style="margin-bottom:.7rem">
    <div class="diag-label" style="color:#fbbf24">Lacunes identifiées</div>
    <div style="color:#cbd5e1;font-size:.9rem">{d.get('diagnostic','')}</div>
  </div>
  <div style="margin-bottom:.7rem">
    <div class="diag-label" style="color:#f87171">Idées reçues fréquentes</div>
    <div style="color:#cbd5e1;font-size:.9rem">{d.get('idees_recues','')}</div>
  </div>
  <div style="margin-bottom:.7rem">
    <div class="diag-label" style="color:#34d399">Plan de remédiation en 3 étapes</div>
    <div style="color:#cbd5e1;font-size:.9rem">{d.get('plan_remediation','')}</div>
  </div>
  <div style="margin-bottom:.5rem">
    <div class="diag-label" style="color:#60a5fa">Exercices recommandés</div>
    <div style="color:#cbd5e1;font-size:.9rem">{d.get('ressources','')}</div>
  </div>
  <div style="color:#34d399;font-size:.88rem;font-weight:600;margin-top:.4rem">{d.get('encouragement','')}</div>
</div>""", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    st.markdown("""
<div style="background:rgba(217,119,6,0.1);border-left:3px solid #fbbf24;
border-radius:0 10px 10px 0;padding:.6rem 1.1rem;margin:1.5rem 0 .8rem">
  <p style="color:#fbbf24;font-weight:800;font-size:1rem;margin:0">🟡 2 choses à approfondir</p>
  <p style="color:rgba(255,255,255,0.4);font-size:.8rem;margin:.2rem 0 0">Identifie ce qui mérite un effort de révision supplémentaire. ✨</p>
</div>""", unsafe_allow_html=True)
    ap1 = st.text_input("Point 1", placeholder="Ex : Différence entre paramètre et argument", key="ap1")
    ap2 = st.text_input("Point 2", placeholder="Ex : Les fonctions avec valeur de retour", key="ap2")

    st.markdown("""
<div style="background:rgba(220,38,38,0.1);border-left:3px solid #f87171;
border-radius:0 10px 10px 0;padding:.6rem 1.1rem;margin:1.5rem 0 .8rem">
  <p style="color:#f87171;font-weight:800;font-size:1rem;margin:0">🔴 1 chose que je n'ai pas comprise</p>
  <p style="color:rgba(255,255,255,0.4);font-size:.8rem;margin:.2rem 0 0">Reconnaître une lacune est le premier pas vers la maîtrise. 🧘‍♂️</p>
</div>""", unsafe_allow_html=True)
    incompris = st.text_input("Notion incomprise", placeholder="Ex : La portée des variables (scope)", key="incompris")

    if st.button("💡 Expliquer avec le Coach IA", type="primary", key="btn_coach"):
        if not incompris.strip():
            st.warning("Indique la notion que tu n'as pas comprise.")
        else:
            contexte = f"{ap1}, {ap2}".strip(", ")
            with st.spinner("Ton Coach IA prépare une explication personnalisée…"):
                try:
                    expl = expliquer_notion(matiere, incompris, contexte)
                    st.session_state["explication"] = expl
                    st.session_state["step_done"] = max(st.session_state.get("step_done", 0), 2)
                except _RateLimitError:
                    st.warning(MSG_PAUSE)
                except Exception as e:
                    st.error(f"Erreur Coach IA : {e}")

    if st.session_state.get("explication"):
        st.markdown("---")
        st.markdown('<p style="color:#c4b5fd;font-weight:800;font-size:1rem">🧑‍🏫 Explication du Coach IA</p>', unsafe_allow_html=True)
        st.markdown(st.session_state["explication"])

        # ── Teach Back (méthode Feynman) ─────────────────────────────────────
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("""
<div style="background:rgba(79,63,240,0.1);border:1px solid rgba(108,99,255,0.25);
border-radius:14px;padding:1rem 1.3rem;margin-bottom:.6rem">
  <p style="color:#a78bfa;font-weight:800;font-size:.95rem;margin:0 0 .4rem">
    🧠 Méthode Feynman — Explique dans tes propres mots
  </p>
  <p style="color:rgba(255,255,255,0.45);font-size:.82rem;margin:0">
    La meilleure façon de vérifier que tu as compris, c'est de ré-expliquer sans regarder.
  </p>
</div>
""", unsafe_allow_html=True)
        tb_texte = st.text_area(
            "✍️ Explique la notion incomprise dans tes propres mots",
            placeholder="Ex : Le scope, c'est la zone dans laquelle une variable existe. Une variable créée dans une fonction...",
            height=110, key="teach_back_texte",
        )
        if st.button("🎯 Évaluer mon explication", key="btn_teach_back"):
            if not tb_texte.strip():
                st.warning("Écris d'abord ton explication !")
            else:
                with st.spinner("L'IA évalue ta compréhension…"):
                    try:
                        tb_result = evaluer_teach_back(matiere, incompris, tb_texte)
                        st.session_state["tb_result"] = tb_result
                    except _RateLimitError:
                        st.warning(MSG_PAUSE)
                    except Exception as e:
                        st.error(f"Erreur : {e}")

        if st.session_state.get("tb_result"):
            r   = st.session_state["tb_result"]
            pct = int(r.get("score", 5)) * 10
            clr = "#06d6a0" if pct >= 70 else ("#fbbf24" if pct >= 40 else "#f87171")
            st.markdown(f"""
<div class="tb-feedback">
  <div style="display:flex;align-items:center;gap:1.2rem;margin-bottom:1rem">
    <div class="tb-score-ring" style="--pct:{pct}">
      <span class="tb-score-num" style="color:{clr}">{r.get('score',0)}<span style="font-size:.7rem">/10</span></span>
    </div>
    <div>
      <div style="font-size:1.5rem">{r.get('emoji','🙂')}</div>
      <div style="color:{clr};font-weight:700;font-size:.9rem">Score : {r.get('score',0)}/10</div>
    </div>
  </div>
  <div style="margin-bottom:.7rem">
    <div class="tb-label" style="color:#34d399">✅ Ce que tu as bien compris</div>
    <div style="color:#cbd5e1;font-size:.9rem">{r.get('points_corrects','')}</div>
  </div>
  <div style="margin-bottom:.7rem">
    <div class="tb-label" style="color:#fbbf24">⚠️ Ce qui manque</div>
    <div style="color:#cbd5e1;font-size:.9rem">{r.get('points_manquants','')}</div>
  </div>
  <div style="margin-bottom:.7rem">
    <div class="tb-label" style="color:#c4b5fd">💡 Reformulation idéale</div>
    <div style="color:#e2e8f0;font-size:.9rem;font-style:italic">« {r.get('reformulation','')} »</div>
  </div>
  <div style="color:#34d399;font-size:.88rem;font-weight:600">{r.get('encouragement','')}</div>
</div>
""", unsafe_allow_html=True)

    card_close()

    # ── ÉTAPE 4 ──────────────────────────────────────────────────────────────
    card_open(f'{badge(4)} Devoir personnalisé')
    st.markdown('<p style="color:rgba(255,255,255,0.5);font-size:.9rem;margin:-.5rem 0 1rem">Un exercice sur-mesure basé sur tes lacunes identifiées.</p>', unsafe_allow_html=True)

    if st.button("📝 Générer mon devoir personnalisé", type="primary", key="btn_devoir"):
        if not objectifs.strip():
            st.warning("Indique les objectifs (étape 2) avant de continuer.")
        elif not incompris.strip() and not ap1.strip():
            st.warning("Remplis d'abord les champs 3-2-1.")
        else:
            ap_txt = f"{ap1}, {ap2}".strip(", ")
            with st.spinner("Génération de ton devoir personnalisé…"):
                try:
                    devoir = generer_devoir(matiere, objectifs, ap_txt, incompris)
                    st.session_state["devoir"] = devoir
                    # Sauvegarde BDD
                    sid = sauvegarder_session({
                        "nom_eleve":         st.session_state.get("nom_eleve", "Anonyme"),
                        "matiere":           matiere,
                        "objectifs":         objectifs,
                        "feedback_prof":     st.session_state.get("feedback_prof", ""),
                        "concept1":          c1, "concept2": c2, "concept3": c3,
                        "qcm_score":         st.session_state.get("qcm_score", -1),
                        "approfondir1":      ap1, "approfondir2": ap2,
                        "notion_incomprise": incompris,
                    })
                    st.session_state["session_id"] = sid
                    st.session_state["step_done"]  = 4
                    # Lexique auto-save
                    if incompris.strip():
                        sauvegarder_lexique(
                            st.session_state.get("nom_eleve","Anonyme"),
                            incompris, matiere
                        )
                    # Gamification
                    nom_ga = st.session_state.get("nom_eleve", "Anonyme") or "Anonyme"
                    xp_ga  = xp_pour_session(st.session_state.get("qcm_score", -1))
                    df_ga  = charger_sessions_eleve(nom_ga)
                    new_xp, badges, streak = update_gamification(nom_ga, xp_ga, df_ga)
                    st.session_state["xp_gained"]  = xp_ga
                    st.session_state["xp_total"]   = new_xp
                    st.session_state["badges_list"] = badges
                    st.session_state["streak"]     = streak
                except _RateLimitError:
                    st.warning(MSG_PAUSE)
                except Exception as e:
                    st.error(f"Erreur : {e}")

    if st.session_state.get("devoir"):
        st.markdown("---")
        st.markdown('<p style="color:#c4b5fd;font-weight:800;font-size:1rem">📚 Ton devoir personnalisé</p>', unsafe_allow_html=True)
        st.markdown(st.session_state["devoir"])
        safe = matiere.replace(" ", "_").replace("/", "_")
        st.download_button("⬇️ Télécharger le devoir (.txt)", data=st.session_state["devoir"],
                           file_name=f"devoir_{safe}.txt", mime="text/plain")
        xp_g = st.session_state.get("xp_gained", 0)
        xp_t = st.session_state.get("xp_total", 0)
        strk = st.session_state.get("streak", 1)
        niv, prog, nxt = niveau_depuis_xp(xp_t)
        st.markdown(f"""
<div style="background:rgba(6,214,160,0.08);border:1px solid rgba(6,214,160,0.3);
border-radius:14px;padding:1.2rem 1.4rem;margin-top:.8rem">
  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:.7rem">
    <span style="font-weight:800;color:#34d399;font-size:1rem">✅ Session sauvegardée !</span>
    <span class="xp-gained">+{xp_g} XP</span>
  </div>
  <div style="display:flex;gap:1.5rem;flex-wrap:wrap;font-size:.85rem;color:#94a3b8;margin-bottom:.8rem">
    <span>🏅 <b style="color:#c4b5fd">{niv}</b></span>
    <span>⚡ <b style="color:#fbbf24">{xp_t} XP total</b></span>
    <span>🔥 <b style="color:#f87171">Streak : {strk} jour{'s' if strk>1 else ''}</b></span>
  </div>
  <div class="niveau-label">Progression vers le niveau suivant ({nxt} XP)</div>
  <div class="xp-bar-wrap"><div class="xp-bar-fill" style="width:{prog}%"></div></div>
  <div style="margin-top:.6rem;font-size:.82rem;color:rgba(255,255,255,0.4)">
    Va voir ton <b style="color:#a78bfa">Bilan du Jour</b> dans la sidebar →
  </div>
</div>
""", unsafe_allow_html=True)
        # Afficher les nouveaux badges
        new_b = st.session_state.get("badges_list", [])
        if new_b:
            badges_html = " ".join(f'<span class="badge-pill">{b}</span>' for b in new_b)
            st.markdown(f"<div style='margin-top:.5rem'>🏆 Badges débloqués : {badges_html}</div>", unsafe_allow_html=True)

    card_close()
    st.markdown('<div class="footer">Lumina Education • Propulsé par Llama 3 via Groq ⚡</div>', unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Page Bilan du Jour (Élève)
# ─────────────────────────────────────────────────────────────────────────────

def page_bilan_eleve():
    inject_css()
    hero("📅 Bilan du Jour", f"Ton résumé d'apprentissage — {date.today().strftime('%d %B %Y')}")

    card_open("🔍 Qui es-tu ?")
    nom_bilan = st.text_input("👤 Entre ton prénom pour voir tes séances", placeholder="Ex : Sophie", key="nom_bilan")
    if st.button("🔎 Voir mon bilan", type="primary", key="btn_voir_bilan"):
        if not nom_bilan.strip():
            st.warning("Entre ton prénom.")
        else:
            st.session_state["bilan_nom"] = nom_bilan.strip()
    card_close()

    nom = st.session_state.get("bilan_nom", "")
    if not nom:
        return

    df = charger_sessions_eleve(nom)
    today = date.today().isoformat()
    df_today = df[df["horodatage"].str.startswith(today)]

    if df_today.empty:
        st.info(f"Aucune séance enregistrée aujourd'hui pour **{nom}**. Complète d'abord ton carnet !")
        return

    sessions_list = df_today.to_dict(orient="records")

    # ── KPIs ──────────────────────────────────────────────────────────────────
    card_open("📊 Résumé de ta journée")
    k1, k2, k3, k4 = st.columns(4)
    scores_valides = [s["qcm_score"] for s in sessions_list if s["qcm_score"] >= 0]
    avg = round(sum(scores_valides)/len(scores_valides), 1) if scores_valides else "—"
    mats_done = list({s["matiere"] for s in sessions_list})

    with k1: kpi("📚", "Séances du jour", len(sessions_list))
    with k2: kpi("🎯", "Score QCM moyen", f"{avg}/3")
    with k3: kpi("✅", "Matières vues", len(mats_done))
    notions_nb = sum(1 for s in sessions_list if s.get("notion_incomprise","").strip())
    with k4: kpi("🔴", "Notions à revoir", notions_nb)
    card_close()

    # ── Cards par matière ─────────────────────────────────────────────────────
    card_open("📖 Détail par matière")
    for s in sessions_list:
        mat   = s.get("matiere","")
        score = s.get("qcm_score", -1)
        score_txt = f"{score}/3 {SCORE_EMOJI.get(score,'')}" if score >= 0 else "Non fait"
        score_cls = "tag-green" if score == 3 else ("tag-yellow" if score == 2 else ("tag-red" if score == 0 else "tag-blue"))

        concepts = [s.get(f"concept{i}","").strip() for i in range(1,4)]
        concepts = [c for c in concepts if c]

        incompris = s.get("notion_incomprise","").strip()
        ap1 = s.get("approfondir1","").strip()
        ap2 = s.get("approfondir2","").strip()

        concepts_html = " ".join(f'<span class="tag tag-blue">✅ {c}</span>' for c in concepts)
        incompris_html = f'<span class="tag tag-red">❓ {incompris}</span>' if incompris else ""
        ap_html = "".join(f'<span class="tag tag-yellow">↗ {a}</span>' for a in [ap1,ap2] if a)

        st.markdown(f"""
<div class="subj-card">
  <div class="subj-header">
    <span style="font-size:1.5rem">{next((e for e,n in MATIERES if n==mat), "📚")}</span>
    <span>{mat}</span>
    <span style="margin-left:auto"><span class="tag {score_cls}">QCM : {score_txt}</span></span>
  </div>
  <div class="subj-body">
    <div style="margin-bottom:.4rem"><b style="color:#a78bfa">Objectifs :</b> {s.get('objectifs','') or '—'}</div>
    <div style="margin-bottom:.3rem"><b style="color:#34d399">Concepts retenus :</b><br>{concepts_html or '—'}</div>
    <div style="margin-bottom:.3rem"><b style="color:#fbbf24">À approfondir :</b><br>{ap_html or '—'}</div>
    <div><b style="color:#f87171">Notion incomprise :</b><br>{incompris_html or '<span class="tag tag-green">Rien 🎉</span>'}</div>
  </div>
</div>
""", unsafe_allow_html=True)

    card_close()

    # ── XP & Badges du jour ──────────────────────────────────────────────────
    g = get_gamification(nom)
    if g["xp"] > 0:
        niv, prog, nxt = niveau_depuis_xp(g["xp"])
        badges_html = " ".join(f'<span class="badge-pill">{b}</span>' for b in g["badges"].split(",") if b) or "<i style='color:#555'>Aucun badge encore</i>"
        card_open("🏆 Tes récompenses")
        st.markdown(f"""
<div style="display:flex;gap:1.5rem;flex-wrap:wrap;align-items:center;margin-bottom:1rem">
  <div style="text-align:center;padding:.8rem 1.2rem;background:rgba(108,99,255,0.15);border-radius:14px;border:1px solid rgba(108,99,255,0.3)">
    <div style="font-size:1.8rem;font-weight:900;color:#a78bfa">{g['xp']}</div>
    <div style="font-size:.75rem;color:rgba(255,255,255,0.4)">XP Total</div>
  </div>
  <div style="text-align:center;padding:.8rem 1.2rem;background:rgba(239,68,68,0.12);border-radius:14px;border:1px solid rgba(239,68,68,0.3)">
    <div style="font-size:1.8rem;font-weight:900;color:#f87171">{g['streak']}</div>
    <div style="font-size:.75rem;color:rgba(255,255,255,0.4)">Jour{'s' if g['streak']>1 else ''} 🔥</div>
  </div>
  <div style="flex:1;min-width:180px">
    <div class="niveau-label" style="margin-bottom:.4rem">Niveau : <b>{niv}</b> → {nxt} XP</div>
    <div class="xp-bar-wrap"><div class="xp-bar-fill" style="width:{prog}%"></div></div>
  </div>
</div>
<div style="margin-top:.3rem">{badges_html}</div>
""", unsafe_allow_html=True)
        card_close()

    # ── Carte de Maîtrise ─────────────────────────────────────────────────────
    df_all = charger_sessions_eleve(nom)
    df_scores = df_all[df_all["qcm_score"] >= 0][["horodatage","matiere","qcm_score"]].copy()

    if not df_scores.empty:
        card_open("🗺️ Carte de Maîtrise par matière")
        st.markdown('<p style="color:rgba(255,255,255,0.45);font-size:.85rem;margin:-.4rem 0 .8rem">Basée sur l\'ensemble de tes sessions — plus le cercle est vert, mieux tu maîtrises !</p>', unsafe_allow_html=True)
        moyennes = df_scores.groupby("matiere").agg(
            score_moy=("qcm_score","mean"),
            nb_sessions=("qcm_score","count")
        ).reset_index()

        items_html = ""
        for _, row in moyennes.iterrows():
            avg   = row["score_moy"]
            pct   = round(avg / 3 * 100)
            nb    = int(row["nb_sessions"])
            mat   = row["matiere"]
            emoji = next((e for e,n in MATIERES if n==mat), "📚")
            clr   = "#06d6a0" if pct >= 80 else ("#fbbf24" if pct >= 50 else "#f87171")
            lbl   = "Expert" if pct >= 80 else ("En progrès" if pct >= 50 else "À renforcer")
            items_html += f"""
<div class="mastery-item">
  <div class="mastery-emoji">{emoji}</div>
  <div class="mastery-mat">{mat}</div>
  <div class="mastery-ring" style="--pct:{pct};--clr:{clr}">
    <span class="mastery-score" style="color:{clr}">{pct}%</span>
  </div>
  <div style="font-size:.75rem;font-weight:700;color:{clr}">{lbl}</div>
  <div class="mastery-sessions">{nb} séance{'s' if nb>1 else ''}</div>
</div>"""
        st.markdown(f'<div class="mastery-grid">{items_html}</div>', unsafe_allow_html=True)
        card_close()

    # ── Graphique de progression ──────────────────────────────────────────────
    if not df_scores.empty:
        card_open("📈 Progression des scores QCM")
        df_scores["date"] = pd.to_datetime(df_scores["horodatage"]).dt.date.astype(str)
        pivot = df_scores.pivot_table(index="date", columns="matiere", values="qcm_score", aggfunc="mean").round(1)
        st.line_chart(pivot, height=220)
        card_close()

    # ── Révisions espacées ────────────────────────────────────────────────────
    card_open("⏰ Plan de révisions (Spaced Repetition)")
    st.markdown('<p style="color:rgba(255,255,255,0.5);font-size:.85rem;margin:-.4rem 0 .8rem">Basé sur tes scores QCM — les matières les plus urgentes sont en haut.</p>', unsafe_allow_html=True)
    revisions = calculer_revisions(df_all)
    for r in revisions[:8]:
        jours_restants = r["urgence"]
        if jours_restants <= 0:
            cls, label = "rev-urgent", "🔴 À réviser AUJOURD'HUI"
        elif jours_restants <= 2:
            cls, label = "rev-urgent", f"🟠 Dans {jours_restants}j"
        elif jours_restants <= 7:
            cls, label = "rev-soon",   f"🟡 Dans {jours_restants}j"
        else:
            cls, label = "rev-ok",     f"🟢 Dans {jours_restants}j"
        st.markdown(f"""
<div class="rev-card {cls}">
  <div style="flex:1">
    <div class="rev-mat">{r['matiere']}</div>
    <div class="rev-notion">❓ {r['notion']}</div>
  </div>
  <div class="rev-date" style="color:{'#f87171' if jours_restants<=2 else '#fbbf24' if jours_restants<=7 else '#34d399'}">{label}</div>
</div>
""", unsafe_allow_html=True)
    card_close()

    # ── Bilan IA ─────────────────────────────────────────────────────────────
    card_open("🤖 Bilan IA personnalisé")
    st.markdown('<p style="color:rgba(255,255,255,0.5);font-size:.88rem;margin:-.5rem 0 1rem">Llama 3 analyse ta journée et te donne des conseils.</p>', unsafe_allow_html=True)

    if st.button("✨ Générer mon bilan de la journée", type="primary", key="btn_bilan_ia"):
        with st.spinner("Llama 3 prépare ton bilan…"):
            try:
                bilan = generer_bilan_journee(nom, sessions_list)
                st.session_state["bilan_ia"] = bilan
            except _RateLimitError:
                st.warning(MSG_PAUSE)
            except Exception as e:
                st.error(f"Erreur bilan : {e}")

    if st.session_state.get("bilan_ia"):
        st.markdown(st.session_state["bilan_ia"])

    card_close()

    # ── Timeline ─────────────────────────────────────────────────────────────
    card_open("⏱️ Timeline de ta journée")
    for s in reversed(sessions_list):
        heure = s.get("horodatage","")[-5:]
        st.markdown(
            f'<p style="color:#94a3b8;font-size:.88rem;margin:.3rem 0">'
            f'<span class="timeline-dot"></span><b style="color:#c4b5fd">{heure}</b>'
            f' — <b style="color:#e2e8f0">{s.get("matiere","")}</b>'
            f' — {s.get("objectifs","")[:60]}…</p>',
            unsafe_allow_html=True
        )
    card_close()

    st.markdown('<div class="footer">Lumina Education • Propulsé par Llama 3 via Groq ⚡</div>', unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Page Tableau de bord Professeur
# ─────────────────────────────────────────────────────────────────────────────

def page_prof():
    inject_css()
    hero("📊 Tableau de bord Professeur", "Analyse des données de vos élèves en temps réel")

    if not st.session_state.get("prof_auth"):
        card_open("🔐 Accès réservé aux professeurs")
        pwd = st.text_input("Mot de passe", type="password", key="pwd_prof")
        if st.button("Se connecter", type="primary"):
            if pwd == PROF_PASSWORD:
                st.session_state["prof_auth"] = True
                st.rerun()
            else:
                st.error("Mot de passe incorrect.")
        card_close()
        return

    df = charger_sessions()
    if df.empty:
        st.info("Aucune session enregistrée pour l'instant.")
        return

    # KPIs
    card_open()
    k1, k2, k3, k4 = st.columns(4)
    scores_v = df[df["qcm_score"] >= 0]["qcm_score"]
    avg_s = round(scores_v.mean(), 1) if not scores_v.empty else "—"
    with k1: kpi("📋", "Sessions totales",   len(df))
    with k2: kpi("👥", "Élèves uniques",      df["nom_eleve"].nunique())
    with k3: kpi("📚", "Matières couvertes",  df["matiere"].nunique())
    with k4: kpi("🎯", "Score QCM moyen",    f"{avg_s}/3")
    card_close()

    # Graphiques
    col_a, col_b = st.columns(2)
    with col_a:
        card_open("📚 Sessions par matière")
        mc = df["matiere"].value_counts().reset_index()
        mc.columns = ["Matière","Sessions"]
        st.bar_chart(mc.set_index("Matière"), color="#4f3ff0")
        card_close()
    with col_b:
        card_open("🎯 Distribution scores QCM")
        sc = df[df["qcm_score"]>=0]["qcm_score"].value_counts().sort_index().reset_index()
        sc.columns = ["Score /3","Nombre"]
        sc["Score /3"] = sc["Score /3"].astype(str)
        st.bar_chart(sc.set_index("Score /3"), color="#2563eb")
        card_close()

    card_open("🔴 Notions les plus incomprises")
    notions = df[df["notion_incomprise"].str.strip() != ""]["notion_incomprise"]
    if not notions.empty:
        nc = notions.value_counts().head(10).reset_index()
        nc.columns = ["Notion","Occurrences"]
        st.dataframe(nc, use_container_width=True, hide_index=True)
    else:
        st.info("Aucune notion incomprise enregistrée.")
    card_close()

    card_open("💬 Feedbacks élèves")
    fb = df[df["feedback_prof"].str.strip()!=""][["horodatage","nom_eleve","matiere","feedback_prof"]]
    if not fb.empty:
        fb.columns = ["Date","Élève","Matière","Feedback"]
        st.dataframe(fb, use_container_width=True, hide_index=True)
    else:
        st.info("Aucun feedback reçu.")
    card_close()

    # ── Alertes élèves en difficulté ─────────────────────────────────────────
    card_open("🚨 Élèves en difficulté")
    df_scores_all = df[df["qcm_score"] >= 0]
    if not df_scores_all.empty:
        moyennes = df_scores_all.groupby("nom_eleve")["qcm_score"].mean().reset_index()
        moyennes.columns = ["Élève", "Score moyen"]
        en_diff = moyennes[moyennes["Score moyen"] < 1.5].sort_values("Score moyen")
        if not en_diff.empty:
            for _, row in en_diff.iterrows():
                notions_eleve = df[
                    (df["nom_eleve"].str.lower() == row["Élève"].lower()) &
                    (df["notion_incomprise"].str.strip() != "")
                ]["notion_incomprise"].tolist()
                notions_str = " • ".join(notions_eleve[:3]) or "—"
                st.markdown(f"""
<div style="background:rgba(220,38,38,0.08);border:1px solid rgba(220,38,38,0.25);
border-radius:12px;padding:.9rem 1.2rem;margin:.4rem 0;display:flex;gap:12px;align-items:center">
  <span style="font-size:1.5rem">⚠️</span>
  <div>
    <div style="font-weight:800;color:#fca5a5">{row['Élève']}</div>
    <div style="font-size:.8rem;color:#94a3b8">Score moyen : <b style="color:#f87171">{row['Score moyen']:.1f}/3</b> — Notions : {notions_str}</div>
  </div>
</div>
""", unsafe_allow_html=True)
        else:
            st.success("Aucun élève en difficulté détecté 🎉")
    else:
        st.info("Pas encore assez de données QCM.")
    card_close()

    # ── Classement XP ─────────────────────────────────────────────────────────
    card_open("🏆 Classement des élèves (XP)")
    conn_xp = sqlite3.connect(DB_PATH)
    df_xp = pd.read_sql_query("SELECT nom_eleve, xp, badges, streak FROM gamification ORDER BY xp DESC", conn_xp)
    conn_xp.close()
    if not df_xp.empty:
        medals = ["🥇","🥈","🥉"] + ["  "] * len(df_xp)
        for i, (_, row) in enumerate(df_xp.iterrows()):
            niv, _, _ = niveau_depuis_xp(row["xp"])
            st.markdown(f"""
<div style="display:flex;align-items:center;gap:12px;padding:.7rem 1rem;
background:rgba(255,255,255,0.03);border-radius:12px;margin:.3rem 0">
  <span style="font-size:1.3rem">{medals[i]}</span>
  <div style="flex:1">
    <div style="font-weight:700;color:#e2e8f0">{row['nom_eleve']}</div>
    <div style="font-size:.78rem;color:#94a3b8">{niv} • 🔥{row['streak']} jours</div>
  </div>
  <span style="font-weight:800;color:#a78bfa">{row['xp']} XP</span>
</div>
""", unsafe_allow_html=True)
    else:
        st.info("Aucun élève avec des points XP pour l'instant.")
    card_close()

    with st.expander("📥 Toutes les sessions & Export CSV"):
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button("⬇️ Exporter CSV",
            data=df.to_csv(index=False, encoding="utf-8-sig"),
            file_name=f"lumina_{date.today().isoformat()}.csv",
            mime="text/csv")

    if st.button("🚪 Se déconnecter", key="logout"):
        st.session_state["prof_auth"] = False
        st.rerun()

    st.markdown('<div class="footer">Lumina Education • Propulsé par Llama 3 via Groq ⚡</div>', unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Page Flashcards
# ─────────────────────────────────────────────────────────────────────────────

def page_flashcards():
    inject_css()
    hero("🃏 Flashcards IA", "Révise tes concepts avec des cartes interactives")

    card_open("🔍 Paramètres")
    nom_fc = st.text_input("👤 Ton prénom", placeholder="Ex : Sophie", key="nom_fc")
    matieres_dispo = [m[1] for m in MATIERES]
    mat_fc = st.selectbox("📚 Matière à réviser", matieres_dispo, key="mat_fc")

    concepts_manuels = []
    col1, col2 = st.columns(2)
    with col1:
        concepts_manuels.append(st.text_input("Concept 1", placeholder="Ex : Les fonctions", key="fc_c1"))
        concepts_manuels.append(st.text_input("Concept 2", placeholder="Ex : Les boucles",   key="fc_c2"))
    with col2:
        concepts_manuels.append(st.text_input("Concept 3", placeholder="Ex : Les listes",    key="fc_c3"))
        concepts_manuels.append(st.text_input("Concept 4 (optionnel)", placeholder="",        key="fc_c4"))

    concepts_fc = [c for c in concepts_manuels if c.strip()]

    # Auto-remplissage depuis la dernière session enregistrée
    if nom_fc.strip() and st.button("📥 Charger depuis ma dernière session", key="btn_load_fc"):
        df_fc = charger_sessions_eleve(nom_fc.strip())
        df_mat = df_fc[df_fc["matiere"] == mat_fc]
        if not df_mat.empty:
            last = df_mat.iloc[0]
            auto = [last.get(f"concept{i}","").strip() for i in range(1,4)]
            auto = [c for c in auto if c]
            st.session_state["fc_concepts_auto"] = auto
            st.success(f"✅ {len(auto)} concepts chargés depuis ta dernière session en {mat_fc}.")
        else:
            st.warning(f"Aucune session trouvée pour {mat_fc}.")

    if st.session_state.get("fc_concepts_auto"):
        concepts_fc = st.session_state["fc_concepts_auto"]
        st.markdown(" ".join(f'<span class="tag tag-blue">✅ {c}</span>' for c in concepts_fc), unsafe_allow_html=True)

    if st.button("✨ Générer mes flashcards", type="primary", key="btn_gen_fc"):
        if not concepts_fc:
            st.warning("Entre au moins un concept ou charge ta dernière session.")
        else:
            with st.spinner("Llama 3 crée tes flashcards…"):
                try:
                    cards = generer_flashcards(mat_fc, concepts_fc)
                    st.session_state["flashcards"]   = cards
                    st.session_state["fc_revealed"]  = {}
                    st.session_state["fc_score"]     = {"ok": 0, "ko": 0}
                except _RateLimitError:
                    st.warning(MSG_PAUSE)
                except Exception as e:
                    st.error(f"Erreur : {e}")
    card_close()

    cards = st.session_state.get("flashcards", [])
    if not cards:
        return

    card_open("🃏 Tes Flashcards")
    st.markdown(f'<p style="color:rgba(255,255,255,0.5);font-size:.88rem;margin:-.4rem 0 1rem">Clique sur <b>Voir la réponse</b>, puis indique si tu savais !</p>', unsafe_allow_html=True)

    revealed = st.session_state.get("fc_revealed", {})
    score    = st.session_state.get("fc_score", {"ok": 0, "ko": 0})

    for i, card in enumerate(cards):
        is_rev = revealed.get(i, False)
        st.markdown(f'<div class="fc-num">Carte {i+1} / {len(cards)}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="fc-card"><span class="fc-recto">❓ {card["recto"]}</span></div>', unsafe_allow_html=True)

        if is_rev:
            st.markdown(f'<div class="fc-card" style="background:rgba(6,214,160,0.08);border-color:rgba(6,214,160,0.3)"><span class="fc-verso">💡 {card["verso"]}</span></div>', unsafe_allow_html=True)
            ca, cb = st.columns(2)
            with ca:
                if st.button("✅ Je savais !", key=f"ok_{i}", type="primary", use_container_width=True):
                    score["ok"] += 1
                    st.session_state["fc_score"] = score
            with cb:
                if st.button("❌ Je ne savais pas", key=f"ko_{i}", use_container_width=True):
                    score["ko"] += 1
                    st.session_state["fc_score"] = score
        else:
            if st.button("👁 Voir la réponse", key=f"rev_{i}", use_container_width=True):
                revealed[i] = True
                st.session_state["fc_revealed"] = revealed
                st.rerun()
        st.markdown("<hr>", unsafe_allow_html=True)

    total_rep = score["ok"] + score["ko"]
    if total_rep > 0:
        pct = int(score["ok"] / total_rep * 100)
        css = "s-good" if pct >= 80 else ("s-mid" if pct >= 50 else "s-bad")
        st.markdown(f'<span class="spill {css}">📊 Score flashcards : {score["ok"]}/{total_rep} ({pct}%)</span>', unsafe_allow_html=True)

    card_close()

    # ── Mode Challenge ────────────────────────────────────────────────────────
    if nom_fc.strip():
        card_open("🎯 Mode Challenge — Quiz surprise toutes matières")
        st.markdown('<p style="color:rgba(255,255,255,0.5);font-size:.85rem;margin:-.4rem 0 .8rem">Llama 3 pioche dans TOUTES tes sessions passées pour te surprendre !</p>', unsafe_allow_html=True)

        if st.button("⚡ Lancer le Challenge !", type="primary", key="btn_challenge"):
            df_chall = charger_sessions_eleve(nom_fc.strip())
            if df_chall.empty:
                st.warning("Aucune session trouvée pour ce prénom.")
            else:
                concepts_all = []
                for _, row in df_chall.iterrows():
                    for i in range(1, 4):
                        c = row.get(f"concept{i}", "").strip()
                        if c:
                            concepts_all.append({"matiere": row["matiere"], "concept": c})
                if len(concepts_all) < 3:
                    st.warning("Pas assez de concepts dans tes sessions. Complète d'abord quelques séances !")
                else:
                    with st.spinner("Génération du challenge surprise…"):
                        try:
                            chall_data = generer_challenge(concepts_all)
                            st.session_state.update({
                                "challenge": chall_data,
                                "chall_rep": {}, "chall_valide": False
                            })
                        except _RateLimitError:
                            st.warning(MSG_PAUSE)
                        except Exception as e:
                            st.error(f"Erreur : {e}")

        if st.session_state.get("challenge"):
            st.markdown("---")
            chall = st.session_state["challenge"]
            for i, q in enumerate(chall.get("questions", [])):
                mat_q = q.get("matiere","")
                st.markdown(f'<div class="qcm-q">❓ [{mat_q}] {q["question"]}</div>', unsafe_allow_html=True)
                choix = st.radio(
                    label=f"Chall Q{i+1}", options=q["options"],
                    key=f"chall_q{i}", label_visibility="collapsed"
                )
                st.session_state["chall_rep"][i] = {
                    "choix": choix[0] if choix else "",
                    "correcte": q["reponse_correcte"],
                    "explication": q.get("explication",""),
                }

            if st.button("✅ Valider le Challenge", key="btn_val_chall"):
                st.session_state["chall_valide"] = True

            if st.session_state.get("chall_valide"):
                score_c = sum(1 for r in st.session_state["chall_rep"].values() if r["choix"] == r["correcte"])
                for i, rep in st.session_state["chall_rep"].items():
                    if rep["choix"] == rep["correcte"]:
                        st.success(f"Q{i+1} ✅ {rep['explication']}")
                    else:
                        st.error(f"Q{i+1} ❌ Correcte : **{rep['correcte']}** — {rep['explication']}")
                css_c = "s-good" if score_c >= 4 else ("s-mid" if score_c >= 2 else "s-bad")
                st.markdown(f'<span class="spill {css_c}">⚡ Challenge : {score_c}/5</span>', unsafe_allow_html=True)
        card_close()

    st.markdown('<div class="footer">Lumina Education • Propulsé par Llama 3 via Groq ⚡</div>', unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Page Lexique Personnel
# ─────────────────────────────────────────────────────────────────────────────

def page_lexique():
    inject_css()
    hero("📖 Mon Lexique Personnel", "Toutes tes notions incomprises — expliquées et mémorisées")

    card_open("🔍 Quel est ton prénom ?")
    nom_lex = st.text_input("👤 Prénom", placeholder="Ex : Sophie", key="nom_lex")
    if st.button("📖 Voir mon lexique", type="primary", key="btn_voir_lex"):
        if not nom_lex.strip():
            st.warning("Entre ton prénom.")
        else:
            st.session_state["lex_nom"] = nom_lex.strip()
    card_close()

    nom_l = st.session_state.get("lex_nom", "")
    if not nom_l:
        return

    df_lex = charger_lexique(nom_l)
    if df_lex.empty:
        st.info(f"Aucune notion dans le lexique de **{nom_l}** pour l'instant. Complète des séances avec des notions incomprises !")
        return

    # Stats
    card_open()
    ka, kb, kc = st.columns(3)
    with ka: kpi("📝", "Notions au lexique", len(df_lex))
    with kb: kpi("✅", "Définies par l'IA",  int((df_lex["definition"] != "").sum()))
    with kc: kpi("📚", "Matières couvertes", df_lex["matiere"].nunique())
    card_close()

    # Filtre par matière
    mats_lex = ["Toutes"] + sorted(df_lex["matiere"].unique().tolist())
    mat_filtre = st.selectbox("Filtrer par matière", mats_lex, key="lex_filtre")
    df_affiche = df_lex if mat_filtre == "Toutes" else df_lex[df_lex["matiere"] == mat_filtre]

    card_open(f"📚 Lexique ({len(df_affiche)} notion{'s' if len(df_affiche)>1 else ''})")

    for _, row in df_affiche.iterrows():
        emoji_mat = next((e for e,n in MATIERES if n==row["matiere"]), "📚")
        has_def   = bool(row.get("definition","").strip())

        st.markdown(f"""
<div class="lex-card">
  <div style="display:flex;justify-content:space-between;align-items:flex-start">
    <div class="lex-notion">❓ {row['notion']}</div>
    <span class="tag {'tag-green' if has_def else 'tag-red'}" style="flex-shrink:0;margin-left:8px">
      {'✅ Définie' if has_def else '⏳ À définir'}
    </span>
  </div>
  <div class="lex-meta">{emoji_mat} {row['matiere']} · {row['horodatage'][:10]}</div>
  {'<div class="lex-def">💡 ' + row['definition'] + '</div>' if has_def else ''}
</div>
""", unsafe_allow_html=True)

        if not has_def:
            if st.button(f"✨ Obtenir la définition IA", key=f"def_{row['id']}"):
                with st.spinner("Génération de la définition…"):
                    try:
                        defn = generer_definition(row["notion"], row["matiere"])
                        sauvegarder_definition(int(row["id"]), defn)
                        st.success("Définition sauvegardée !")
                        st.rerun()
                    except _RateLimitError:
                        st.warning(MSG_PAUSE)
                    except Exception as e:
                        st.error(f"Erreur : {e}")

    card_close()

    # Export lexique
    csv_lex = df_lex[["notion","definition","matiere","horodatage"]].to_csv(index=False, encoding="utf-8-sig")
    st.download_button("⬇️ Exporter mon lexique (.csv)", data=csv_lex,
                       file_name=f"lexique_{nom_l}.csv", mime="text/csv")

    st.markdown('<div class="footer">Lumina Education • Propulsé par Llama 3 via Groq ⚡</div>', unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Page Métacognition
# ─────────────────────────────────────────────────────────────────────────────

STRATEGIES_LISTE = [
    "📖 Lecture et relecture du cours",
    "✍️ Prise de notes personnelles",
    "🃏 Flashcards / cartes mémo",
    "🎯 Exercices pratiques",
    "🧑‍🏫 Teach Back (réexpliquer à voix haute)",
    "🗺️ Carte mentale / schéma",
    "🤝 Travail en groupe / entre pairs",
    "🔍 Recherche d'exemples concrets",
    "📹 Vidéos explicatives",
    "🔄 Répétition espacée",
]


def page_metacognition():
    inject_css()
    hero("🧠 Journal Métacognitif", "Apprends à apprendre — connais tes stratégies")

    st.markdown("""
<div style="background:rgba(139,92,246,0.09);border:1px solid rgba(139,92,246,0.25);
border-radius:16px;padding:1rem 1.5rem;margin-bottom:1.2rem">
  <p style="color:#c4b5fd;font-size:.95rem;margin:0">
    🧠 La <b>métacognition</b> c'est <i>penser sur sa propre façon d'apprendre</i>.
    Les élèves qui la pratiquent progressent jusqu'à <b style="color:#a78bfa">40% plus vite</b>.
    Prends 5 minutes pour réfléchir à ta séance — c'est un investissement. 🌿
  </p>
</div>
""", unsafe_allow_html=True)

    card_open("🔍 Identification")
    nom_meta = st.text_input("👤 Ton prénom", placeholder="Ex : Sophie", key="nom_meta")
    card_close()

    if not nom_meta.strip():
        st.info("Entre ton prénom pour accéder à ton journal métacognitif.")
        return

    tab1, tab2, tab3, tab4 = st.tabs([
        "📔 Journal de séance",
        "🌸 Taxonomie de Bloom",
        "🗺️ Carte Mentale IA",
        "📈 Mon Évolution",
    ])

    # ══════════════════════════════════════════════════════════════════
    # TAB 1 — Journal KWL + Réflexion + Analyse IA
    # ══════════════════════════════════════════════════════════════════
    with tab1:
        card_open(f'{badge(1)} 📋 Tableau KWL — Ce que je sais / veux savoir / ai appris')
        st.markdown("""
<div class="kwl-grid">
  <div class="kwl-col">
    <div class="kwl-head" style="color:#60a5fa">🔵 K — Je SAIS déjà</div>
    <div style="font-size:.8rem;color:rgba(255,255,255,0.4)">Active tes connaissances antérieures</div>
  </div>
  <div class="kwl-col">
    <div class="kwl-head" style="color:#fbbf24">🟡 W — Je VEUX savoir</div>
    <div style="font-size:.8rem;color:rgba(255,255,255,0.4)">Fixe ton intention d'apprentissage</div>
  </div>
  <div class="kwl-col">
    <div class="kwl-head" style="color:#34d399">🟢 L — J'AI APPRIS</div>
    <div style="font-size:.8rem;color:rgba(255,255,255,0.4)">Consolide tes nouveaux savoirs</div>
  </div>
</div>
""", unsafe_allow_html=True)
        col_k, col_w, col_l = st.columns(3)
        with col_k:
            kwl_k = st.text_area("Ce que je sais déjà…", height=100,
                                  placeholder="Ex : Je sais que la dérivée mesure une variation…",
                                  key="kwl_k")
        with col_w:
            kwl_w = st.text_area("Ce que je veux savoir…", height=100,
                                  placeholder="Ex : Je veux comprendre comment calculer la dérivée d'une composée…",
                                  key="kwl_w")
        with col_l:
            kwl_l = st.text_area("Ce que j'ai appris…", height=100,
                                  placeholder="Ex : J'ai appris que (f∘g)' = g' × f'∘g…",
                                  key="kwl_l")
        card_close()

        card_open(f'{badge(2)} 🎯 Contexte de la séance')
        col_mat_m, col_chap_m = st.columns(2)
        with col_mat_m:
            mat_meta = st.selectbox("📚 Matière", [m[1] for m in MATIERES], key="mat_meta")
        with col_chap_m:
            chap_meta_opts = CHAPITRES.get(mat_meta, ["Chapitre libre"])
            chap_meta = st.selectbox("📖 Chapitre", chap_meta_opts, key="chap_meta")
        card_close()

        card_open(f'{badge(3)} 💭 Ma réflexion après la séance')

        # Confiance avant / après
        st.markdown('<p style="color:#a78bfa;font-weight:700;margin:.3rem 0 .5rem">⚡ Niveau de confiance</p>',
                    unsafe_allow_html=True)
        col_ca, col_cb = st.columns(2)
        with col_ca:
            conf_avant = st.slider("🔵 Avant la séance", 0, 10, 5, key="conf_avant_meta",
                                   help="0 = je ne savais rien, 10 = j'étais expert")
        with col_cb:
            conf_apres = st.slider("🟢 Après la séance", 0, 10, 7, key="conf_apres_meta",
                                   help="0 = toujours perdu, 10 = je maîtrise parfaitement")

        delta = conf_apres - conf_avant
        delta_color = "#34d399" if delta > 0 else ("#f87171" if delta < 0 else "#fbbf24")
        delta_txt = f"+{delta}" if delta > 0 else str(delta)
        st.markdown(
            f'<p style="color:{delta_color};font-size:.9rem;margin:.2rem 0 1rem">'
            f'Progression de confiance : <b>{delta_txt} point(s)</b></p>',
            unsafe_allow_html=True)

        # Stratégies
        st.markdown('<p style="color:#a78bfa;font-weight:700;margin:.5rem 0 .4rem">🛠️ Stratégies utilisées pendant cette séance</p>',
                    unsafe_allow_html=True)
        strategies_sel = st.multiselect(
            "Coche tout ce que tu as utilisé :",
            STRATEGIES_LISTE, key="strategies_meta",
            label_visibility="collapsed",
        )

        col_a1, col_a2 = st.columns(2)
        with col_a1:
            meta_aide = st.text_area(
                "✅ Ce qui m'a aidé à comprendre",
                placeholder="Ex : Les exemples concrets du prof, les schémas…",
                height=90, key="meta_aide",
            )
        with col_a2:
            meta_diff = st.text_area(
                "⚠️ Ce qui était difficile",
                placeholder="Ex : La notation, les démonstrations abstraites…",
                height=90, key="meta_diff",
            )
        meta_amelio = st.text_area(
            "🔄 Ce que je ferais différemment la prochaine fois",
            placeholder="Ex : Commencer par les exercices simples avant d'attaquer les complexes…",
            height=75, key="meta_amelio",
        )
        card_close()

        # Bouton Analyser + Sauvegarder
        col_s1, col_s2 = st.columns([2, 1])
        with col_s1:
            if st.button("🧠 Analyser mon profil d'apprentissage avec l'IA", type="primary", key="btn_meta_ia"):
                with st.spinner("L'IA analyse tes stratégies et ton profil d'apprenant…"):
                    try:
                        objectif_meta = f"{chap_meta}"
                        result_meta = analyser_metacognition(
                            mat_meta, objectif_meta,
                            kwl_k, ", ".join(strategies_sel),
                            meta_aide, meta_diff, meta_amelio,
                            conf_avant, conf_apres,
                        )
                        st.session_state["meta_result"] = result_meta
                        sauvegarder_metacognition({
                            "nom_eleve": nom_meta,
                            "matiere": mat_meta,
                            "chapitre": chap_meta,
                            "connaisances_anterieures": kwl_k,
                            "strategies": ", ".join(strategies_sel),
                            "aide": meta_aide,
                            "difficultes": meta_diff,
                            "amelioration": meta_amelio,
                            "confiance_avant": conf_avant,
                            "confiance_apres": conf_apres,
                            "analyse_ia": json.dumps(result_meta, ensure_ascii=False),
                        })
                        st.success("✅ Réflexion sauvegardée !")
                    except _RateLimitError:
                        st.warning(MSG_PAUSE)
                    except Exception as e:
                        st.error(f"Erreur : {e}")
        with col_s2:
            if st.button("💾 Sauvegarder sans IA", key="btn_meta_save"):
                sauvegarder_metacognition({
                    "nom_eleve": nom_meta, "matiere": mat_meta, "chapitre": chap_meta,
                    "connaisances_anterieures": kwl_k,
                    "strategies": ", ".join(strategies_sel),
                    "aide": meta_aide, "difficultes": meta_diff,
                    "amelioration": meta_amelio,
                    "confiance_avant": conf_avant, "confiance_apres": conf_apres,
                })
                st.success("✅ Journal sauvegardé !")

        # Résultat analyse IA
        if st.session_state.get("meta_result"):
            r = st.session_state["meta_result"]
            st.markdown(f"""
<div class="meta-section">
  <p style="color:#a78bfa;font-weight:800;font-size:1.05rem;margin:0 0 .9rem">
    🧠 Analyse de ton profil d'apprenant
  </p>
  <div style="display:flex;gap:12px;flex-wrap:wrap;margin-bottom:.9rem">
    <div style="background:rgba(139,92,246,0.15);border:1px solid rgba(139,92,246,0.35);
    border-radius:50px;padding:.35rem 1rem;font-size:.85rem;font-weight:700;color:#c4b5fd">
      🎭 {r.get('profil_apprenant','—')}
    </div>
  </div>
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:.8rem;margin-bottom:.9rem">
    <div style="background:rgba(5,150,105,0.1);border-radius:12px;padding:.9rem 1rem">
      <div style="font-size:.75rem;font-weight:800;color:#34d399;text-transform:uppercase;letter-spacing:.7px;margin-bottom:.4rem">✅ Points forts</div>
      <div style="font-size:.88rem;color:#cbd5e1">{r.get('points_forts','')}</div>
    </div>
    <div style="background:rgba(79,63,240,0.1);border-radius:12px;padding:.9rem 1rem">
      <div style="font-size:.75rem;font-weight:800;color:#a78bfa;text-transform:uppercase;letter-spacing:.7px;margin-bottom:.4rem">📈 Stratégies à renforcer</div>
      <div style="font-size:.88rem;color:#cbd5e1">{r.get('strategies_a_renforcer','')}</div>
    </div>
  </div>
  <div style="background:rgba(251,191,36,0.1);border-radius:12px;padding:.9rem 1rem;margin-bottom:.8rem">
    <div style="font-size:.75rem;font-weight:800;color:#fbbf24;text-transform:uppercase;letter-spacing:.7px;margin-bottom:.4rem">💡 Conseil clé pour ta prochaine séance</div>
    <div style="font-size:.9rem;color:#e2e8f0;font-weight:500">{r.get('conseil_cle','')}</div>
  </div>
  <div style="font-size:.8rem;color:#94a3b8;margin-bottom:.5rem">
    <b style="color:#60a5fa">Analyse confiance :</b> {r.get('analyse_confiance','')}
  </div>
  <div style="color:#34d399;font-size:.9rem;font-weight:600">{r.get('encouragement','')}</div>
</div>""", unsafe_allow_html=True)

    # ══════════════════════════════════════════════════════════════════
    # TAB 2 — Taxonomie de Bloom
    # ══════════════════════════════════════════════════════════════════
    with tab2:
        card_open("🌸 6 questions de Bloom — Du plus simple au plus profond")
        st.markdown("""
<p style="color:rgba(255,255,255,0.5);font-size:.88rem;margin:-.4rem 0 1rem">
La <b>taxonomie de Bloom</b> classe les apprentissages du <span style="color:#f87171">simple rappel</span>
à la <span style="color:#a78bfa">création originale</span>.
Ces 6 questions t'aident à mesurer la <b>profondeur réelle</b> de ta compréhension.
</p>""", unsafe_allow_html=True)

        mat_bl = st.selectbox("📚 Matière", [m[1] for m in MATIERES], key="mat_bloom")
        obj_bl = st.text_input("🎯 Notion ou objectif", placeholder="Ex : La dérivée d'une fonction composée", key="obj_bloom")

        if st.button("🌸 Générer les 6 questions de Bloom", type="primary", key="btn_bloom"):
            if not obj_bl.strip():
                st.warning("Indique une notion ou un objectif.")
            else:
                with st.spinner("Génération des 6 niveaux cognitifs…"):
                    try:
                        bloom_data = generer_questions_bloom(mat_bl, obj_bl)
                        st.session_state["bloom_data"] = bloom_data
                    except _RateLimitError:
                        st.warning(MSG_PAUSE)
                    except Exception as e:
                        st.error(f"Erreur : {e}")

        BLOOM_COLORS = ["#f87171", "#fb923c", "#fbbf24", "#34d399", "#60a5fa", "#a78bfa"]
        if st.session_state.get("bloom_data"):
            niveaux = st.session_state["bloom_data"].get("niveaux", [])
            st.markdown("<br>", unsafe_allow_html=True)
            for i, niv in enumerate(niveaux):
                clr = BLOOM_COLORS[i] if i < len(BLOOM_COLORS) else "#a78bfa"
                st.markdown(f"""
<div class="bloom-card" style="border-left-color:{clr}">
  <div class="bloom-level" style="color:{clr}">
    {niv.get('emoji','')} {niv.get('niveau','')}
    <span class="bloom-verb">{niv.get('verbe','')}</span>
  </div>
  <div class="bloom-q">{niv.get('question','')}</div>
</div>""", unsafe_allow_html=True)

                rep_key = f"bloom_rep_{i}"
                st.text_area(f"Ta réponse au niveau {i+1} :", height=75,
                             placeholder="Écris ta réponse ici…", key=rep_key,
                             label_visibility="collapsed")
        card_close()

    # ══════════════════════════════════════════════════════════════════
    # TAB 3 — Carte Mentale IA
    # ══════════════════════════════════════════════════════════════════
    with tab3:
        card_open("🗺️ Carte Mentale IA — Organise tes connaissances")
        st.markdown("""
<p style="color:rgba(255,255,255,0.5);font-size:.88rem;margin:-.4rem 0 1rem">
L'IA génère une <b>carte mentale structurée</b> à partir de tes concepts.
Visualise les connexions entre les idées pour ancrer l'apprentissage.
</p>""", unsafe_allow_html=True)

        mat_cm = st.selectbox("📚 Matière", [m[1] for m in MATIERES], key="mat_cm")
        obj_cm = st.text_input("🎯 Objectif / notion centrale", placeholder="Ex : Les fonctions exponentielles", key="obj_cm")
        concepts_cm_raw = st.text_area(
            "🔑 Concepts clés de la séance (un par ligne)",
            placeholder="Ex :\ne^x\nDérivée de e^x = e^x\nLimites en ±∞\nApplications à la croissance",
            height=110, key="concepts_cm",
        )
        concepts_cm = [c.strip() for c in concepts_cm_raw.split("\n") if c.strip()]

        if st.button("🗺️ Générer la Carte Mentale", type="primary", key="btn_cm"):
            if not obj_cm.strip():
                st.warning("Indique un objectif ou une notion centrale.")
            else:
                with st.spinner("Construction de la carte mentale…"):
                    try:
                        cm = generer_carte_mentale(mat_cm, obj_cm, concepts_cm)
                        st.session_state["carte_mentale"] = cm
                    except _RateLimitError:
                        st.warning(MSG_PAUSE)
                    except Exception as e:
                        st.error(f"Erreur : {e}")

        if st.session_state.get("carte_mentale"):
            st.markdown("---")
            st.markdown(
                f'<div style="background:rgba(79,63,240,0.1);border:1px solid rgba(108,99,255,0.25);'
                f'border-radius:16px;padding:1.4rem 1.6rem">{st.session_state["carte_mentale"]}</div>',
                unsafe_allow_html=True,
            )
            st.download_button(
                "⬇️ Télécharger la carte (.txt)",
                data=st.session_state["carte_mentale"],
                file_name=f"carte_mentale_{mat_cm}.txt",
                mime="text/plain",
            )
        card_close()

    # ══════════════════════════════════════════════════════════════════
    # TAB 4 — Évolution métacognitive
    # ══════════════════════════════════════════════════════════════════
    with tab4:
        df_meta = charger_metacognition(nom_meta)
        if df_meta.empty:
            st.info("Aucune entrée métacognitive enregistrée. Commence par remplir ton journal !")
            return

        card_open("📊 Évolution de ta confiance au fil du temps")
        df_conf = df_meta[["horodatage", "confiance_avant", "confiance_apres"]].copy()
        df_conf["horodatage"] = pd.to_datetime(df_conf["horodatage"]).dt.strftime("%d/%m %H:%M")
        df_conf = df_conf.set_index("horodatage")
        df_conf.columns = ["Confiance avant", "Confiance après"]
        st.line_chart(df_conf, height=220)

        avg_av  = df_meta["confiance_avant"].mean()
        avg_ap  = df_meta["confiance_apres"].mean()
        avg_del = avg_ap - avg_av
        del_clr = "#34d399" if avg_del >= 0 else "#f87171"
        k1m, k2m, k3m = st.columns(3)
        with k1m: kpi("🔵", "Conf. moyenne avant", f"{avg_av:.1f}/10")
        with k2m: kpi("🟢", "Conf. moyenne après", f"{avg_ap:.1f}/10")
        with k3m: kpi("📈", "Gain moyen", f"+{avg_del:.1f}" if avg_del >= 0 else f"{avg_del:.1f}")
        card_close()

        card_open("📔 Historique des réflexions")
        for _, row in df_meta.head(10).iterrows():
            bar_pct_av = int(row["confiance_avant"] * 10)
            bar_pct_ap = int(row["confiance_apres"] * 10)
            st.markdown(f"""
<div class="meta-history-entry">
  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:.5rem">
    <span style="font-weight:700;color:#c4b5fd">{row['matiere']} — {row['chapitre'][:40]}…</span>
    <span style="font-size:.75rem;color:rgba(255,255,255,0.3)">{row['horodatage']}</span>
  </div>
  <div style="display:flex;gap:1.5rem;margin-bottom:.5rem;font-size:.82rem">
    <span>🔵 Avant : <b style="color:#60a5fa">{row['confiance_avant']}/10</b></span>
    <span>🟢 Après : <b style="color:#34d399">{row['confiance_apres']}/10</b></span>
    <span>Stratégies : <b style="color:#a78bfa">{len(row['strategies'].split(',')) if row['strategies'] else 0}</b></span>
  </div>
  <div class="conf-bar-wrap" style="margin-bottom:.3rem">
    <div class="conf-bar-fill" style="width:{bar_pct_ap}%"></div>
  </div>
  {f'<div style="font-size:.8rem;color:#94a3b8;margin-top:.4rem">⚠️ Difficultés : {row["difficultes"][:80]}…</div>' if row.get("difficultes","").strip() else ""}
</div>""", unsafe_allow_html=True)
        card_close()

    st.markdown('<div class="footer">Lumina Education • Propulsé par Llama 3 via Groq ⚡</div>', unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Navigation
# ─────────────────────────────────────────────────────────────────────────────

st.set_page_config(page_title="Lumina Education", page_icon="🎓", layout="centered")

with st.sidebar:
    st.markdown("""
<div style="text-align:center;padding:1rem 0 .5rem">
  <div style="font-size:2.5rem">🎓</div>
  <div style="font-size:1.2rem;font-weight:900;color:#a78bfa;letter-spacing:-.5px">Lumina</div>
  <div style="font-size:.75rem;color:rgba(255,255,255,0.35);margin-top:.2rem">Education</div>
</div>
""", unsafe_allow_html=True)
    st.markdown("---")
    page = st.radio(
        "Menu",
        [
            "🎒  Espace Élève",
            "📅  Bilan du Jour",
            "🃏  Flashcards",
            "📖  Lexique",
            "🧠  Métacognition",
            "📊  Tableau Professeur",
        ],
        label_visibility="collapsed",
        key="nav",
    )
    st.markdown("---")
    st.markdown("<p style='font-size:.72rem;color:rgba(255,255,255,0.2);text-align:center'>v6.0 • Llama 3 via Groq</p>", unsafe_allow_html=True)

if   page.startswith("🎒"): page_eleve()
elif page.startswith("📅"): page_bilan_eleve()
elif page.startswith("🃏"): page_flashcards()
elif page.startswith("📖"): page_lexique()
elif page.startswith("🧠"): page_metacognition()
else:                        page_prof()
