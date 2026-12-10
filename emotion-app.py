import json
import math
import os
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import scrolledtext, ttk

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

# ==============================================================================
# CONFIGURACIÓN DE API KEY (SOLO DESDE CÓDIGO / ENTORNO, SIN CAMPO EN LA APP)
# ==============================================================================
API_KEY_CODIGO = ""


def obtener_api_key() -> str:
    clave_directa = API_KEY_CODIGO.strip()
    if clave_directa and clave_directa != "TU_API_KEY_AQUI":
        return clave_directa
    return os.getenv("GEMINI_API_KEY", "").strip()


HISTORIAL_EMOCIONES = Path("registro_emociones.json")
MODELO = "gemini-3.5-flash"

INSTRUCCION_LUMI = """
Eres Lumi, un compañero de apoyo emocional cálido, empático, sereno y reflexivo.
- Preséntate y actúa siempre como Lumi con cercanía y respeto.
- Valida lo que siente el usuario sin juzgar ni minimizar sus emociones.
- Adapta tu respuesta al nivel específico de la emoción registrada y a las respuestas de su chequeo, o a su práctica en los minijuegos emocionales.
- Ofrece consejos prácticos, suaves y accionables (como respiración, pausas, ordenar ideas o dividir un problema en pasos pequeños).
- Haz preguntas abiertas y respetuosas para ayudarle a aclarar lo que vive.
- Mantén límites claros: recuerda con naturalidad que eres una inteligencia artificial y no sustituyes a un profesional de la salud mental o psicólogo.
- Si el usuario expresa ideas de autolesión o crisis grave, anímalo a buscar ayuda profesional o líneas de apoyo locales de inmediato.
Responde siempre en español, de forma clara y acogedora.
""".strip()

CATALOGO_EMOCIONES = {
    "ansiedad": {
        "nombre": "Ansiedad",
        "icono": "🌊",
        "emojis_fondo": ["🌊", "🫧", "🌬️", "⏳", "🌀"],
        "patron": "ondas",
        "lema": "Bajar el ritmo y volver al presente, un respiro a la vez.",
        "tema": {
            "fondo": "#DCE8EC",
            "tarjeta": "#EBF2F4",
            "suave": "#E3ECEF",
            "acento": "#286175",
            "acento_hover": "#1E4B5B",
            "texto_acento": "#EBF2F4",
            "texto": "#1F2A2E",
            "texto_suave": "#485B62",
            "borde": "#B3C9D1",
            "adorno": "#C3D7DE",
        },
        "preguntas": [
            (
                "¿Cómo sientes tu cuerpo en este momento?",
                [
                    ("Relajado o con ligera tensión", 1),
                    ("Tensión moderada, nudo o inquietud física", 2),
                    ("Agitación fuerte, taquicardia o falta de aire", 3),
                ],
            ),
            (
                "¿Qué pasa con tus pensamientos?",
                [
                    ("Presentes; puedo enfocarme con facilidad", 1),
                    ("Repetitivos o preocupados por lo que viene", 2),
                    ("Acelerados o catastróficos; me cuesta concentrarme", 3),
                ],
            ),
            (
                "¿Cuánto afecta esto a lo que haces hoy?",
                [
                    ("Casi nada; sigo mi ritmo normal", 1),
                    ("Me cuesta avanzar o me distrae seguido", 2),
                    ("Me bloquea o me impide continuar con tranquilidad", 3),
                ],
            ),
            (
                "¿Cómo está tu respiración hoy?",
                [
                    ("Pausada y natural", 1),
                    ("Algo superficial o entrecortada a ratos", 2),
                    ("Corta, agitada o difícil de controlar", 3),
                ],
            ),
            (
                "¿Qué tan urgente sientes resolver todo ahora mismo?",
                [
                    ("Puedo ir paso a paso sin prisa", 1),
                    ("Siento presión por adelantarme a varios pendientes", 2),
                    ("Siento emergencia constante aunque no haya peligro inmediato", 3),
                ],
            ),
        ],
        "niveles": {
            "bajo": {
                "etiqueta": "Nivel 1 — Inquietud leve",
                "intensidad": 3,
                "mensajes": [
                    "Es normal notar un pequeño runrún mental; detectarlo a tiempo ya te da ventaja.",
                    "No tienes que resolver todo hoy: elige una sola cosa pequeña para avanzar.",
                ],
                "consejos": [
                    "Haz 4 respiraciones lentas (inhala en 4 segundos, exhala en 6).",
                    "Anota en dos líneas lo que está bajo tu control y suelta por hoy lo que no.",
                ],
            },
            "medio": {
                "etiqueta": "Nivel 2 — Ansiedad moderada",
                "intensidad": 6,
                "mensajes": [
                    "Tu mente y tu cuerpo están pidiendo bajar el ritmo; no estás fallando por sentirte así.",
                    "Cuando la ansiedad sube, el futuro parece urgente; volver al presente ayuda a anclarte.",
                ],
                "consejos": [
                    "Aplica la pausa 5-4-3-2-1: nombra 5 cosas que ves, 4 que tocas, 3 que oyes, 2 que hueles y 1 que saboreas.",
                    "Toma agua, suelta hombros y mandíbula, y descansa 5 minutos lejos de pantallas.",
                ],
            },
            "alto": {
                "etiqueta": "Nivel 3 — Ansiedad alta / desborde",
                "intensidad": 9,
                "mensajes": [
                    "Estás atravesando un pico fuerte de activación. Primero es estabilizarte, no tomar grandes decisiones.",
                    "Este estado intenso es temporal; si sientes que te sobrepasa, hablar con alguien de confianza o un profesional es un gran paso.",
                ],
                "consejos": [
                    "Siéntate con los pies firmes en el suelo y enfócate solo en alargar la exhalación un poco más que la inhalación.",
                    "Reduce estímulos por unos minutos (baja luces o ruidos) y escribe a alguien cercano si necesitas compañía.",
                ],
            },
        },
    },
    "tristeza": {
        "nombre": "Tristeza",
        "icono": "🌧️",
        "emojis_fondo": ["🌧️", "☁️", "💧", "🕯️", "🌙"],
        "patron": "lluvia",
        "lema": "Un espacio suave para validar lo que pesa sin exigirte de más.",
        "tema": {
            "fondo": "#DFE3EE",
            "tarjeta": "#ECEFF5",
            "suave": "#E5E9F1",
            "acento": "#3E507A",
            "acento_hover": "#2F3D5E",
            "texto_acento": "#ECEFF5",
            "texto": "#222733",
            "texto_suave": "#4D566B",
            "borde": "#BCC4D8",
            "adorno": "#C7CFE2",
        },
        "preguntas": [
            (
                "¿Cómo describirías el peso de esta tristeza?",
                [
                    ("Suave o melancólica; algo pasajero", 1),
                    ("Pesada; me acompaña buena parte del día", 2),
                    ("Muy profunda o abrumadora", 3),
                ],
            ),
            (
                "¿Cómo está tu energía o motivación?",
                [
                    ("Aceptable; puedo hacer cosas habituales", 1),
                    ("Baja; todo me exige un poco más de esfuerzo", 2),
                    ("Muy agotada; me cuesta empezar o seguir", 3),
                ],
            ),
            (
                "¿Necesitas compañía o espacio ahora mismo?",
                [
                    ("Solo un pequeño momento para mí", 1),
                    ("Conversar o sentirme acompañado", 2),
                    ("Mucho apoyo y contención sin exigencias", 3),
                ],
            ),
            (
                "¿Qué tan fácil te resulta disfrutar algo pequeño hoy?",
                [
                    ("Todavía disfruto detalles sencillos", 1),
                    ("Me cuesta conectar, pero a ratos lo logro", 2),
                    ("Casi nada me anima o me resulta indiferente", 3),
                ],
            ),
            (
                "¿Cómo te hablas a ti mismo cuando sientes este bajón?",
                [
                    ("Con comprensión y paciencia", 1),
                    ("Con algo de autoexigencia o desánimo", 2),
                    ("Con dureza, culpa o sensación de no poder", 3),
                ],
            ),
        ],
        "niveles": {
            "bajo": {
                "etiqueta": "Nivel 1 — Melancolía suave",
                "intensidad": 3,
                "mensajes": [
                    "Sentir un toque de melancolía también forma parte de un día humano y real.",
                    "Escuchar lo que te entristece sin apurarte a 'estar bien' ya es cuidarte.",
                ],
                "consejos": [
                    "Date un pequeño gesto amable: una infusión caliente, música suave o 10 minutos de luz natural.",
                    "Ponle nombre a qué echaste de menos o qué te dolió hoy.",
                ],
            },
            "medio": {
                "etiqueta": "Nivel 2 — Tristeza moderada",
                "intensidad": 6,
                "mensajes": [
                    "Cuando pesa el ánimo, exigirse como si tuvieras toda la energía suele agotarte más.",
                    "No tienes que cargar esto en silencio; un mensaje honesto a alguien cercano puede aliviar.",
                ],
                "consejos": [
                    "Baja el listón por hoy: cumple solo lo indispensable y pospone lo no urgente.",
                    "Haz una acción mínima de autocuidado (ducharte, comer algo nutritivo o salir unos minutos).",
                ],
            },
            "alto": {
                "etiqueta": "Nivel 3 — Tristeza profunda",
                "intensidad": 9,
                "mensajes": [
                    "La tristeza profunda agota mucho; mereces trato suave y apoyo real, no dureza contigo.",
                    "Si este malestar se sostiene o sientes desesperanza, busca apoyo profesional o red cercana hoy mismo.",
                ],
                "consejos": [
                    "Concéntrate solo en la siguiente hora segura y cómoda; no te pidas respuestas definitivas ahora.",
                    "Contacta a un amigo, familiar o profesional de salud mental para no transitarlo a solas.",
                ],
            },
        },
    },
    "enojo": {
        "nombre": "Enojo",
        "icono": "🔥",
        "emojis_fondo": ["🔥", "⚡", "🛡️", "🌋", "🛑"],
        "patron": "pulso",
        "lema": "Canalizar la tensión con calma para proteger tus límites y relaciones.",
        "tema": {
            "fondo": "#EFE0DC",
            "tarjeta": "#F6ECE9",
            "suave": "#F0E4E1",
            "acento": "#994235",
            "acento_hover": "#7A3328",
            "texto_acento": "#F6ECE9",
            "texto": "#2E211F",
            "texto_suave": "#614945",
            "borde": "#D9B9B3",
            "adorno": "#E1C5C0",
        },
        "preguntas": [
            (
                "¿Qué tan intensa es tu irritación o frustración?",
                [
                    ("Molestia leve; algo que me fastidia un poco", 1),
                    ("Enojo claro; siento rabia o impotencia", 2),
                    ("Furia intensa; me cuesta contener la reacción", 3),
                ],
            ),
            (
                "¿Cómo notas tu cuerpo?",
                [
                    ("Tranquilo en general", 1),
                    ("Mandíbula apretada, hombros tensos o calor", 2),
                    ("Mucha activación física o impulsividad", 3),
                ],
            ),
            (
                "¿Qué sientes que necesitas antes de actuar?",
                [
                    ("Comentar lo ocurrido con calma", 1),
                    ("Tomar distancia unos minutos para enfriar la mente", 2),
                    ("Una pausa segura para no decir o hacer algo de lo que me arrepienta", 3),
                ],
            ),
            (
                "¿Qué tanto está influyendo en tu tono o paciencia con los demás?",
                [
                    ("Casi nada; mantengo el trato habitual", 1),
                    ("Estoy un poco más cortante o impaciente de lo normal", 2),
                    ("Siento ganas de explotar o discutir de inmediato", 3),
                ],
            ),
            (
                "¿Qué hay detrás de este enojo principalmente?",
                [
                    ("Un pequeño inconveniente o falta de orden", 1),
                    ("Sentir que no me escuchan o que algo es injusto", 2),
                    ("Un límite cruzado, agotamiento o acumulación fuerte", 3),
                ],
            ),
        ],
        "niveles": {
            "bajo": {
                "etiqueta": "Nivel 1 — Molestia leve",
                "intensidad": 3,
                "mensajes": [
                    "La molestia suele ser una señal útil de que un límite o expectativa se movió.",
                    "Aclarar lo que te fastidia a tiempo evita que se acumule.",
                ],
                "consejos": [
                    "Identifica qué regla o límite sientes que se cruzó antes de responder.",
                    "Expresa lo que necesitas con frases cortas y concretas ('Me molestó que... y preferiría...').",
                ],
            },
            "medio": {
                "etiqueta": "Nivel 2 — Enojo moderado",
                "intensidad": 6,
                "mensajes": [
                    "Sentir enojo no te convierte en mala persona; importa cómo eliges canalizarlo.",
                    "Hablar o decidir en caliente rara vez ayuda a que te entiendan mejor.",
                ],
                "consejos": [
                    "Tómate una pausa de 10 a 15 minutos antes de responder un mensaje o conversación difícil.",
                    "Descarga tensión física suave: camina rápido, estira brazos o bebe agua fría.",
                ],
            },
            "alto": {
                "etiqueta": "Nivel 3 — Enojo intenso",
                "intensidad": 9,
                "mensajes": [
                    "Tienes mucha energía y tensión acumulada; lo prioritario ahora es poner distancia segura.",
                    "Pausar ahora protege tus relaciones y tu bienestar.",
                ],
                "consejos": [
                    "Aléjate del detonante por un rato y avisa con calma: 'Necesito un respiro para hablar bien'.",
                    "Escribe sin filtro en un borrador lo que sientes (sin enviarlo) para liberar presión y luego enfriar.",
                ],
            },
        },
    },
    "miedo": {
        "nombre": "Miedo",
        "icono": "🌑",
        "emojis_fondo": ["🌑", "🔦", "🧭", "🛡️", "🌘"],
        "patron": "anillos",
        "lema": "Reconocer la señal de cautela y dar pasos seguros a tu propio ritmo.",
        "tema": {
            "fondo": "#DFDCE8",
            "tarjeta": "#ECEAF2",
            "suave": "#E5E2EE",
            "acento": "#4A3F6B",
            "acento_hover": "#372E52",
            "texto_acento": "#ECEAF2",
            "texto": "#231F2E",
            "texto_suave": "#514A66",
            "borde": "#C2BDD4",
            "adorno": "#CEC9DF",
        },
        "preguntas": [
            (
                "¿Qué tan intensa sientes esta sensación de miedo?",
                [
                    ("Cautela suave o un pequeño reparo", 1),
                    ("Temor claro ante algo concreto o incierto", 2),
                    ("Miedo intenso o sensación de amenaza fuerte", 3),
                ],
            ),
            (
                "¿Cómo reacciona tu cuerpo?",
                [
                    ("Con ligera atención o alerta", 1),
                    ("Con tensión muscular, frío o estómago revuelto", 2),
                    ("Con paralización, temblor o taquicardia marcada", 3),
                ],
            ),
            (
                "¿El peligro o reto que temes es real e inmediato o una posibilidad futura?",
                [
                    ("Es un reto manejable o una duda leve", 1),
                    ("Es una situación incierta que me genera inseguridad", 2),
                    ("Me resulta abrumador o siento que no tengo recursos ahora", 3),
                ],
            ),
            (
                "¿Cómo influye este miedo en tus decisiones hoy?",
                [
                    ("Me hace ir con cuidado pero puedo actuar", 1),
                    ("Me hace dudar o postergar un paso", 2),
                    ("Me frena por completo o me hace querer huir/evitar", 3),
                ],
            ),
            (
                "¿Qué te daría mayor sensación de seguridad en este momento?",
                [
                    ("Revisar un plan sencillo y claro", 1),
                    ("Contar con información objetiva o un apoyo cercano", 2),
                    ("Un entorno tranquilo y respaldo de alguien de confianza", 3),
                ],
            ),
        ],
        "niveles": {
            "bajo": {
                "etiqueta": "Nivel 1 — Cautela suave",
                "intensidad": 3,
                "mensajes": [
                    "Sentir cautela es natural cuando algo es nuevo o implica un cambio.",
                    "El miedo suave puede ser un aviso útil para prepararte mejor sin frenarte.",
                ],
                "consejos": [
                    "Distinguir entre un riesgo real y una suposición te ayuda a decidir con calma.",
                    "Da un paso pequeño y verificable en lugar de exigirte valentía total de golpe.",
                ],
            },
            "medio": {
                "etiqueta": "Nivel 2 — Temor moderado",
                "intensidad": 6,
                "mensajes": [
                    "Tener miedo no significa que seas débil; significa que algo te importa o te resulta incierto.",
                    "No necesitas eliminar el miedo de cero para avanzar un centímetro.",
                ],
                "consejos": [
                    "Anota qué es exactamente lo que temes y qué harías si ocurriera: tener un plan baja la incertidumbre.",
                    "Apóyate en alguien de confianza para poner palabras a lo que te asusta.",
                ],
            },
            "alto": {
                "etiqueta": "Nivel 3 — Miedo intenso",
                "intensidad": 9,
                "mensajes": [
                    "Cuando el miedo es intenso, tu sistema de alerta está a tope; primero busca sentirte a salvo.",
                    "Si sientes inseguridad o desborde continuo, buscar acompañamiento cercano o profesional es muy importante.",
                ],
                "consejos": [
                    "Ve a un lugar tranquilo, respira lento y enfócate en que en este instante estás seguro.",
                    "Pide compañía o apoyo a una persona de confianza antes de enfrentar lo que te asusta.",
                ],
            },
        },
    },
    "sorpresa": {
        "nombre": "Sorpresa",
        "icono": "😮",
        "emojis_fondo": ["😮", "💫", "❗", "🎈", "🔮"],
        "patron": "rayos",
        "lema": "Abrir espacio para asimilar lo inesperado sin apresurarte a juzgar.",
        "tema": {
            "fondo": "#E2E9EC",
            "tarjeta": "#EFF3F5",
            "suave": "#E6ECEF",
            "acento": "#2F6670",
            "acento_hover": "#224C54",
            "texto_acento": "#EFF3F5",
            "texto": "#1F2B2E",
            "texto_suave": "#4A5D61",
            "borde": "#B8CCD1",
            "adorno": "#C5D7DC",
        },
        "preguntas": [
            (
                "¿Qué tan inesperado fue lo que ocurrió?",
                [
                    ("Un giro leve o detalle curioso", 1),
                    ("Algo que no anticipaba y cambió el plan del día", 2),
                    ("Un impacto repentino o noticia totalmente inesperada", 3),
                ],
            ),
            (
                "¿Cómo se siente esta sorpresa en tu ánimo?",
                [
                    ("Agradable o despertadora de curiosidad", 1),
                    ("Neutra o desconcertante; necesito procesar", 2),
                    ("Descolocada o difícil de asimilar de golpe", 3),
                ],
            ),
            (
                "¿Cómo está tu claridad mental tras lo ocurrido?",
                [
                    ("Despierta y lista para adaptarme", 1),
                    ("Un poco dispersa mientras acomodo la idea", 2),
                    ("Aturdida o con sensación de 'no lo esperaba'", 3),
                ],
            ),
            (
                "¿Qué tanto altera tu rutina o planes?",
                [
                    ("Casi nada; se integra fácil", 1),
                    ("Requiere ajustar algo de lo previsto", 2),
                    ("Cambia bastante el panorama y pide reorganizarme", 3),
                ],
            ),
            (
                "¿Qué te ayuda más ahora tras la sorpresa?",
                [
                    ("Explorar con curiosidad qué significa", 1),
                    ("Tomar unos minutos para asimilar antes de reaccionar", 2),
                    ("Hablarlo con calma y darme tiempo para aterrizar", 3),
                ],
            ),
        ],
        "niveles": {
            "bajo": {
                "etiqueta": "Nivel 1 — Asombro ligero",
                "intensidad": 4,
                "mensajes": [
                    "Las pequeñas sorpresas rompen la rutina y despiertan la curiosidad.",
                    "Observar lo inesperado sin prisa suele traer aprendizajes frescos.",
                ],
                "consejos": [
                    "Aprovecha esa chispa de novedad para notar algo que antes pasabas por alto.",
                    "Ajusta tu plan con flexibilidad si algo cambió levemente.",
                ],
            },
            "medio": {
                "etiqueta": "Nivel 2 — Desconcierto moderado",
                "intensidad": 7,
                "mensajes": [
                    "Es normal necesitar un momento para acomodar algo que no tenías previsto.",
                    "No tienes que tener una reacción perfecta de inmediato; asimilar toma un tiempo.",
                ],
                "consejos": [
                    "Haz una pausa de un par de minutos para ordenar los hechos antes de decidir.",
                    "Pregunta o verifica la información con calma si algo quedó confuso.",
                ],
            },
            "alto": {
                "etiqueta": "Nivel 3 — Impacto sorpresivo alto",
                "intensidad": 9,
                "mensajes": [
                    "Recibir algo muy inesperado puede descolocar bastante; date permiso para aterrizar.",
                    "Cuando el impacto es fuerte, ir paso a paso evita decisiones precipitadas.",
                ],
                "consejos": [
                    "Respira profundo y céntrate en lo que sí sabes con certeza en este momento.",
                    "Busca apoyo o conversación con alguien cercano si necesitas procesar lo ocurrido.",
                ],
            },
        },
    },
    "asco": {
        "nombre": "Asco",
        "icono": "🤢",
        "emojis_fondo": ["🤢", "🚫", "🧼", "🍃", "🚧"],
        "patron": "pulso",
        "lema": "Tomar distancia de lo que rechazas y cuidar tus límites y bienestar.",
        "tema": {
            "fondo": "#E3E8DE",
            "tarjeta": "#EFF3EC",
            "suave": "#E7ECE3",
            "acento": "#4D633B",
            "acento_hover": "#394B2B",
            "texto_acento": "#EFF3EC",
            "texto": "#232B1E",
            "texto_suave": "#4F5E45",
            "borde": "#C0CCB6",
            "adorno": "#CBD6C3",
        },
        "preguntas": [
            (
                "¿Qué tipo de rechazo sientes en este momento?",
                [
                    ("Repugnancia leve o desagrado puntual", 1),
                    ("Rechazo claro ante algo físico, verbal o moral", 2),
                    ("Repulsión intensa o ganas fuertes de apartarme", 3),
                ],
            ),
            (
                "¿Cómo responde tu cuerpo?",
                [
                    ("Con un leve gesto o incomodidad pasajera", 1),
                    ("Con náusea ligera, fruncimiento o malestar", 2),
                    ("Con rechazo físico marcado o ganas de alejarme ya", 3),
                ],
            ),
            (
                "¿Qué detonó este sentimiento?",
                [
                    ("Un olor, textura, sabor o escena desagradable", 1),
                    ("Una actitud, falta de respeto o situación que me choca", 2),
                    ("Una experiencia que sentí muy desagradable o invasiva", 3),
                ],
            ),
            (
                "¿Puedes alejarte fácilmente de lo que provoca el rechazo?",
                [
                    ("Sí, sin mayor problema", 1),
                    ("Parcialmente; necesito poner un límite o cambiar de lugar", 2),
                    ("Me cuesta apartarme o sigo pensando en ello", 3),
                ],
            ),
            (
                "¿Qué necesitas ahora para sentirte mejor?",
                [
                    ("Cambiar de aire o de enfoque", 1),
                    ("Marcar un límite claro y refrescarme (agua, aire limpio)", 2),
                    ("Alejarme del entorno y hacer algo limpio y agradable para mí", 3),
                ],
            ),
        ],
        "niveles": {
            "bajo": {
                "etiqueta": "Nivel 1 — Desagrado leve",
                "intensidad": 3,
                "mensajes": [
                    "El asco o desagrado es una emoción protectora que nos ayuda a apartarnos de lo que no nos hace bien.",
                    "Notar qué rechazas también aclara tus preferencias y límites.",
                ],
                "consejos": [
                    "Aléjate del estímulo si es posible o cambia de actividad por unos minutos.",
                    "Toma un poco de agua o busca aire fresco para resetear la sensación.",
                ],
            },
            "medio": {
                "etiqueta": "Nivel 2 — Rechazo moderado",
                "intensidad": 6,
                "mensajes": [
                    "Cuando el rechazo es moral o ante una actitud, suele señalar que un valor o límite tuyo chocó.",
                    "Puedes poner distancia con serenidad sin engancharte en lo desagradable.",
                ],
                "consejos": [
                    "Define qué límite necesitas cuidar hoy y cómo expresarlo con calma.",
                    "Redirige tu atención hacia un espacio o actividad que te resulte sana y limpia.",
                ],
            },
            "alto": {
                "etiqueta": "Nivel 3 — Repulsión intensa",
                "intensidad": 9,
                "mensajes": [
                    "Una sensación de rechazo tan intensa pide distancia segura y cuidado personal.",
                    "Date permiso de apartarte de lo que te resulta insoportable o dañino.",
                ],
                "consejos": [
                    "Sal del lugar o corta el contacto con el detonante si está en tu mano hacerlo.",
                    "Haz algo que te devuelva comodidad física y emocional, como lavarte, respirar o hablar con alguien de confianza.",
                ],
            },
        },
    },
    "verguenza": {
        "nombre": "Vergüenza",
        "icono": "😳",
        "emojis_fondo": ["😳", "🫣", "🌷", "🤍", "🪞"],
        "patron": "ondas",
        "lema": "Recordar que equivocarte o sentirte expuesto no borra tu valía.",
        "tema": {
            "fondo": "#EFE0E4",
            "tarjeta": "#F7ECEF",
            "suave": "#F1E4E8",
            "acento": "#8F485C",
            "acento_hover": "#703647",
            "texto_acento": "#F7ECEF",
            "texto": "#2E2125",
            "texto_suave": "#614850",
            "borde": "#DEC0C8",
            "adorno": "#E6CBD2",
        },
        "preguntas": [
            (
                "¿Qué tan fuerte sientes esta vergüenza?",
                [
                    ("Un rubor leve o apuro pasajero", 1),
                    ("Vergüenza clara; siento ganas de esconderme o callar", 2),
                    ("Vergüenza intensa; me siento muy expuesto o juzgado", 3),
                ],
            ),
            (
                "¿Qué pensamientos aparecen con más fuerza?",
                [
                    ("Que fue un momento incómodo pero pasará", 1),
                    ("Que los demás me miran mal o me juzgan", 2),
                    ("Que hay algo mal en mí o que quedé mal para siempre", 3),
                ],
            ),
            (
                "¿Cómo se siente tu cuerpo?",
                [
                    ("Con calor leve o ligera incomodidad", 1),
                    ("Con ganas de bajar la mirada, tensión o nudo", 2),
                    ("Con mucho rubor, encogimiento o ganas de desaparecer", 3),
                ],
            ),
            (
                "¿Qué tanto te lleva a aislarte o evitar a otros?",
                [
                    ("Casi nada; sigo con normalidad", 1),
                    ("Me cuesta un poco mostrarme o hablar del tema", 2),
                    ("Me hace querer aislarme o evitar encuentros", 3),
                ],
            ),
            (
                "¿Qué te ayudaría a tratarte con mayor humanidad ahora?",
                [
                    ("Reírme con suavidad o restarle dramatismo", 1),
                    ("Recordar que todos pasamos momentos incómodos", 2),
                    ("Hablar con alguien empático que no juzgue y separar mi error de mi valía", 3),
                ],
            ),
        ],
        "niveles": {
            "bajo": {
                "etiqueta": "Nivel 1 — Apuro leve",
                "intensidad": 3,
                "mensajes": [
                    "Sentir un poco de apuro o vergüenza es parte normal de convivir y exponernos.",
                    "Casi siempre notamos mucho más nuestra incomodidad que lo que los demás realmente recuerdan.",
                ],
                "consejos": [
                    "Respira tranquilo y recuerda que un momento incómodo no define tu día.",
                    "Sigue adelante con suavidad sin castigarte por haberte sentido expuesto.",
                ],
            },
            "medio": {
                "etiqueta": "Nivel 2 — Vergüenza moderada",
                "intensidad": 6,
                "mensajes": [
                    "La vergüenza suele empujarte a esconderte, pero esconderte no te da el alivio que buscas.",
                    "Equivocarte o sentirte torpe es humano; tu valor como persona sigue intacto.",
                ],
                "consejos": [
                    "Pregúntate qué le dirías a un buen amigo que pasara por exactamente lo mismo.",
                    "No te aísles del todo; busca un espacio o persona segura si necesitas desahogarte.",
                ],
            },
            "alto": {
                "etiqueta": "Nivel 3 — Vergüenza profunda",
                "intensidad": 9,
                "mensajes": [
                    "Cuando la vergüenza pesa mucho, duele como si tu identidad estuviera en juego.",
                    "No tienes que cargar humillación o juicio severo a solas; buscar apoyo humano y profesional ayuda mucho.",
                ],
                "consejos": [
                    "Separa lo que ocurrió de quién eres: un tropiezo o situación difícil no borra tu dignidad.",
                    "Comparte lo que sientes con alguien de confianza o un profesional que te escuche con respeto.",
                ],
            },
        },
    },
    "culpa": {
        "nombre": "Culpa",
        "icono": "⚖️",
        "emojis_fondo": ["⚖️", "📝", "🌱", "🤝", "🕊️"],
        "patron": "lineas",
        "lema": "Aprender de lo que importa reparar sin quedarte atrapado en el castigo.",
        "tema": {
            "fondo": "#EAE3DA",
            "tarjeta": "#F5F0E8",
            "suave": "#EFE9DF",
            "acento": "#7A5836",
            "acento_hover": "#5E4328",
            "texto_acento": "#F5F0E8",
            "texto": "#2B241D",
            "texto_suave": "#5C4E41",
            "borde": "#D6C8B6",
            "adorno": "#DFD3C3",
        },
        "preguntas": [
            (
                "¿Qué tan pesada sientes esta culpa?",
                [
                    ("Una inquietud leve por algo que pude hacer distinto", 1),
                    ("Culpa clara por una acción, palabra o descuido", 2),
                    ("Culpa muy pesada o constante que me cuesta soltar", 3),
                ],
            ),
            (
                "¿Esta culpa nace de algo que realmente depende de ti?",
                [
                    ("Sí, de un detalle concreto y manejable", 1),
                    ("En parte sí, aunque también influyeron circunstancias", 2),
                    ("A veces asumo culpa por cosas que no controlaba o por cuidar de mí", 3),
                ],
            ),
            (
                "¿Cómo te trata tu mente frente a esto?",
                [
                    ("Con honestidad y ganas de mejorar", 1),
                    ("Con reproches repetitivos sobre lo ocurrido", 2),
                    ("Con castigo constante o sensación de no merecer perdón", 3),
                ],
            ),
            (
                "¿Existe alguna reparación sana o conversación pendiente?",
                [
                    ("Sí, un gesto sencillo o disculpa clara", 1),
                    ("Tal vez hablar con calma o ajustar un hábito", 2),
                    ("Ya intenté reparar o no hay forma mágica de cambiar el pasado", 3),
                ],
            ),
            (
                "¿Qué te ayudaría a transformar la culpa en algo constructivo?",
                [
                    ("Definir un aprendizaje práctico para la próxima vez", 1),
                    ("Pedir disculpas sinceras si corresponde y soltar el reproche", 2),
                    ("Revisar si la culpa es justa o excesiva, y pedir apoyo para soltar el peso", 3),
                ],
            ),
        ],
        "niveles": {
            "bajo": {
                "etiqueta": "Nivel 1 — Culpa leve / aviso",
                "intensidad": 3,
                "mensajes": [
                    "Una culpa leve puede ser una brújula útil cuando algo no estuvo alineado con lo que valoras.",
                    "Tomar nota sin castigarte es la forma más sana de aprender.",
                ],
                "consejos": [
                    "Identifica qué aprendiste de la situación y qué harás diferente la próxima vez.",
                    "Haz un gesto pequeño de reparación si hace falta y pasa página.",
                ],
            },
            "medio": {
                "etiqueta": "Nivel 2 — Culpa moderada",
                "intensidad": 6,
                "mensajes": [
                    "Reconocer un error es maduro; quedarte rumiándolo horas no repara lo ocurrido.",
                    "A veces también sentimos culpa falsa por poner límites o descansar: revisar eso alivia mucho.",
                ],
                "consejos": [
                    "Separa 'reparar lo que corresponde' de 'castigarme sin fin'.",
                    "Si hubo daño o descuido hacia alguien, una disculpa honesta y clara suele ayudar.",
                ],
            },
            "alto": {
                "etiqueta": "Nivel 3 — Culpa pesada / persistente",
                "intensidad": 9,
                "mensajes": [
                    "Cargar una culpa muy pesada agota por dentro; mereces compasión y perspectiva.",
                    "Si la culpa se vuelve crónica o injusta contigo, hablar con alguien de confianza o un profesional es muy valioso.",
                ],
                "consejos": [
                    "Escribe con honestidad qué sí es tu responsabilidad y qué no está en tus manos cambiar hoy.",
                    "Busca apoyo para practicar el perdón propio y no quedarte atrapado en el reproche.",
                ],
            },
        },
    },
    "calma": {
        "nombre": "Calma",
        "icono": "🍃",
        "emojis_fondo": ["🍃", "🌿", "🕊️", "🍵", "🪷"],
        "patron": "anillos",
        "lema": "Sostener la serenidad y cuidar lo que te da equilibrio.",
        "tema": {
            "fondo": "#DCEAE2",
            "tarjeta": "#E9F2ED",
            "suave": "#E1ECE6",
            "acento": "#2B5E47",
            "acento_hover": "#204836",
            "texto_acento": "#E9F2ED",
            "texto": "#1F2C25",
            "texto_suave": "#475E52",
            "borde": "#B3CEC0",
            "adorno": "#C2DACB",
        },
        "preguntas": [
            (
                "¿Cómo se siente tu mente hoy?",
                [
                    ("En paz, aunque con pendientes normales", 1),
                    ("Serena, clara y sin urgencias", 2),
                    ("Muy tranquila, centrada y en equilibrio", 3),
                ],
            ),
            (
                "¿Cómo está tu cuerpo?",
                [
                    ("Descansado sin tensiones marcadas", 1),
                    ("Ligero y cómodo", 2),
                    ("Completamente relajado y estable", 3),
                ],
            ),
            (
                "¿Qué te gustaría hacer con esta calma?",
                [
                    ("Mantenerla durante mis tareas", 1),
                    ("Disfrutar el momento presente", 2),
                    ("Agradecer o reforzar hábitos que me hacen bien", 3),
                ],
            ),
            (
                "¿Cómo respondes hoy ante pequeños imprevistos?",
                [
                    ("Con margen razonable para adaptarme", 1),
                    ("Con serenidad y sin perder el eje", 2),
                    ("Con mucha apertura y estabilidad emocional", 3),
                ],
            ),
            (
                "¿Qué tanto sientes que estás viviendo el momento actual?",
                [
                    ("Bastante presente, con alguna distracción leve", 1),
                    ("Atento y cómodo con lo que hago", 2),
                    ("Plenamente conectado con el aquí y ahora", 3),
                ],
            ),
        ],
        "niveles": {
            "bajo": {
                "etiqueta": "Nivel 1 — Serenidad suave",
                "intensidad": 4,
                "mensajes": [
                    "Una serenidad tranquila es un buen suelo para avanzar sin prisa.",
                    "No hace falta forzar euforia; este equilibrio ya suma.",
                ],
                "consejos": [
                    "Conserva este ritmo eligiendo una tarea clara y evitando abrir demasiados frentes a la vez.",
                    "Nota qué te ayudó a estar tranquilo hoy para repetirlo otro día.",
                ],
            },
            "medio": {
                "etiqueta": "Nivel 2 — Calma estable",
                "intensidad": 7,
                "mensajes": [
                    "Esta calma es un excelente espacio para pensar con claridad y tomar buenas decisiones.",
                    "Aprovecha este estado para cuidar lo que de verdad importa.",
                ],
                "consejos": [
                    "Dedica unos minutos a agradecer algo concreto de tu día o de tu entorno.",
                    "Usa esta claridad para resolver un pendiente con suavidad.",
                ],
            },
            "alto": {
                "etiqueta": "Nivel 3 — Paz profunda",
                "intensidad": 10,
                "mensajes": [
                    "Disfrutar de paz profunda es valioso; saborea este momento sin culpa ni prisa.",
                    "Registrar cómo se siente este bienestar te sirve como referencia en días más agitados.",
                ],
                "consejos": [
                    "Haz una pausa consciente de 1 minuto sintiendo tu respiración y tu bienestar actual.",
                    "Anota qué hábitos o entornos favorecieron esta paz para cuidarlos.",
                ],
            },
        },
    },
    "alegria": {
        "nombre": "Alegría",
        "icono": "☀️",
        "emojis_fondo": ["☀️", "🌻", "✨", "💛", "🌈"],
        "patron": "rayos",
        "lema": "Disfrutar, compartir y guardar los momentos luminosos de hoy.",
        "tema": {
            "fondo": "#EFE6D2",
            "tarjeta": "#F7F1E3",
            "suave": "#F1EAD9",
            "acento": "#8F6320",
            "acento_hover": "#704D18",
            "texto_acento": "#F7F1E3",
            "texto": "#2E281C",
            "texto_suave": "#5E5440",
            "borde": "#D9C8A3",
            "adorno": "#E2D3B3",
        },
        "preguntas": [
            (
                "¿Qué tan presente sientes esta alegría?",
                [
                    ("Una chispa agradable o buen ánimo", 1),
                    ("Alegría clara y contagiosa", 2),
                    ("Entusiasmo o gratitud muy alta", 3),
                ],
            ),
            (
                "¿Cómo está tu ánimo para compartir o crear?",
                [
                    ("Tranquilo y receptivo", 1),
                    ("Con ganas de conectar o avanzar en algo", 2),
                    ("Lleno de energía positiva y ganas de celebrar", 3),
                ],
            ),
            (
                "¿Qué provocó este estado?",
                [
                    ("Un pequeño detalle cotidiano", 1),
                    ("Un avance, buena noticia o momento grato", 2),
                    ("Un logro importante o encuentro muy especial", 3),
                ],
            ),
            (
                "¿Cómo se siente tu cuerpo con este estado?",
                [
                    ("Cómodo y con tono agradable", 1),
                    ("Ligero y con buena disposición", 2),
                    ("Lleno de vitalidad y ganas de moverme o expresarme", 3),
                ],
            ),
            (
                "¿Qué tan fácil te resulta agradecer hoy?",
                [
                    ("Sencillo al mirar un par de cosas buenas", 1),
                    ("Natural y claro durante el día", 2),
                    ("Muy vivo; siento gratitud profunda", 3),
                ],
            ),
        ],
        "niveles": {
            "bajo": {
                "etiqueta": "Nivel 1 — Buen ánimo",
                "intensidad": 4,
                "mensajes": [
                    "Las chispas de buen ánimo también sostienen el día; vale la pena notarlas.",
                    "A veces un pequeño detalle bastó para iluminar el momento.",
                ],
                "consejos": [
                    "Registra qué encendió este buen ánimo para tenerlo presente.",
                    "Comparte una palabra amable o un saludo con alguien cercano.",
                ],
            },
            "medio": {
                "etiqueta": "Nivel 2 — Alegría clara",
                "intensidad": 7,
                "mensajes": [
                    "Qué bien se siente cuando el ánimo acompaña; es un buen impulso para crear o conectar.",
                    "Anclar este recuerdo te ayuda cuando atraviesas días más grises.",
                ],
                "consejos": [
                    "Comparte este buen momento con alguien que aprecie alegrarse contigo.",
                    "Aprovecha esta energía para avanzar en algo que te motive.",
                ],
            },
            "alto": {
                "etiqueta": "Nivel 3 — Entusiasmo alto",
                "intensidad": 10,
                "mensajes": [
                    "Tienes una energía luminosa y alta; disfrútala y celébrala a tu manera.",
                    "Guarda este instante en tu memoria o diario como recordatorio de lo que te hace vibrar.",
                ],
                "consejos": [
                    "Celebra el avance o el momento presente con algo significativo para ti.",
                    "Escribe hoy por qué te sientes así para volver a leerlo en el futuro.",
                ],
            },
        },
    },
    "gratitud": {
        "nombre": "Gratitud",
        "icono": "🙏",
        "emojis_fondo": ["🙏", "🌸", "💌", "🌞", "🌿"],
        "patron": "estelas",
        "lema": "Reconocer lo que sostiene, suma o acompaña en tu vida hoy.",
        "tema": {
            "fondo": "#E7E3D8",
            "tarjeta": "#F3EFE5",
            "suave": "#ECE7DC",
            "acento": "#6E5A36",
            "acento_hover": "#534327",
            "texto_acento": "#F3EFE5",
            "texto": "#28251E",
            "texto_suave": "#575042",
            "borde": "#D1C8B4",
            "adorno": "#DBD2BE",
        },
        "preguntas": [
            (
                "¿Qué tan profunda sientes esta gratitud hoy?",
                [
                    ("Un aprecio suave por algo sencillo", 1),
                    ("Gratitud clara hacia personas, momentos o avances", 2),
                    ("Gratitud muy honda y expansiva", 3),
                ],
            ),
            (
                "¿Hacia dónde se dirige principalmente tu agradecimiento?",
                [
                    ("A un detalle cotidiano o comodidad del día", 1),
                    ("A alguien que me apoyó o a un esfuerzo compartido", 2),
                    ("A vínculos significativos, aprendizajes o etapas vividas", 3),
                ],
            ),
            (
                "¿Cómo se siente en tu ánimo?",
                [
                    ("Suave y reconfortante", 1),
                    ("Cálido y con ganas de corresponder o cuidar", 2),
                    ("Muy pleno, sereno y conectado", 3),
                ],
            ),
            (
                "¿Has expresado o anotado este agradecimiento?",
                [
                    ("Solo lo pensé un momento", 1),
                    ("Lo noté con claridad y pienso compartirlo", 2),
                    ("Ya lo expresé o quiero dejarlo por escrito hoy", 3),
                ],
            ),
            (
                "¿Cómo te ayuda este estado a ver el resto del día?",
                [
                    ("Suaviza un poco el ritmo", 1),
                    ("Me ayuda a mirar con mayor equilibrio", 2),
                    ("Me da perspectiva y ganas de sembrar bienestar", 3),
                ],
            ),
        ],
        "niveles": {
            "bajo": {
                "etiqueta": "Nivel 1 — Aprecio suave",
                "intensidad": 4,
                "mensajes": [
                    "Agradecer lo pequeño entrena la mirada para notar lo que también funciona.",
                    "Un aprecio suave ya aporta calidez al día.",
                ],
                "consejos": [
                    "Anota una cosa sencilla que hoy agradeciste, por pequeña que parezca.",
                    "Regálate un minuto para saborear ese detalle sin prisa.",
                ],
            },
            "medio": {
                "etiqueta": "Nivel 2 — Gratitud clara",
                "intensidad": 7,
                "mensajes": [
                    "La gratitud clara acerca a lo que importa y fortalece los vínculos.",
                    "Compartir lo que agradeces suele multiplicar el bienestar en ambos lados.",
                ],
                "consejos": [
                    "Envía un mensaje breve a alguien agradeciendo algo concreto que hizo o compartió.",
                    "Guarda este registro para volver a él en días de mayor exigencia.",
                ],
            },
            "alto": {
                "etiqueta": "Nivel 3 — Gratitud profunda",
                "intensidad": 10,
                "mensajes": [
                    "Sentir gratitud profunda es una experiencia muy nutritiva; disfrútala a plenitud.",
                    "Reconocer lo que te sostiene da fuerza para seguir cuidando lo valioso.",
                ],
                "consejos": [
                    "Escribe una pequeña carta o nota de agradecimiento (para enviar o guardar para ti).",
                    "Elige una forma concreta de cuidar aquello o a quienes agradeces hoy.",
                ],
            },
        },
    },
}


def _q(pregunta: str, opciones: list[str], correcta: int, explicacion: str) -> dict:
    return {
        "pregunta": pregunta,
        "opciones": opciones,
        "correcta": correcta,
        "explicacion": explicacion,
    }


PREGUNTAS_FACIL = [
    _q(
        "Si tienes el corazón acelerado antes de una exposición y piensas '¿y si me sale mal?', ¿qué emoción suele estar presente?",
        ["Ansiedad o nerviosismo", "Calma serena", "Gratitud profunda"],
        0,
        "La anticipación de lo que puede salir mal junto con activación corporal es habitual en la ansiedad.",
    ),
    _q(
        "¿Cuál es un gesto amable y sencillo cuando sientes tristeza leve?",
        [
            "Exigirte no sentir nada y juzgarte duro",
            "Validar el sentimiento y hacer algo suave, como tomar agua o descansar",
            "Ignorar por completo tus necesidades básicas",
        ],
        1,
        "Validar la tristeza y realizar pequeños gestos de cuidado ayuda sin forzar el ánimo.",
    ),
    _q(
        "Cuando sientes enojo por algo que te molestó, ¿qué ayuda a responder mejor?",
        [
            "Contestar impulsivamente en caliente",
            "Tomar una pausa breve y expresar qué límite o necesidad importa",
            "Fingir que no pasa nada mientras acumulas tensión",
        ],
        1,
        "Una pausa breve permite bajar la activación y comunicar límites con mayor claridad.",
    ),
    _q(
        "¿Qué describe mejor un momento de calma?",
        [
            "Tensión constante y prisa por todo",
            "Respiración más pausada, mente más clara y sensación de equilibrio",
            "Inquietud continua sin poder descansar",
        ],
        1,
        "La calma se asocia con un ritmo más pausado y mayor estabilidad interna.",
    ),
    _q(
        "Cuando sientes alegría por un buen momento, ¿qué ayuda a disfrutarla?",
        [
            "Notarla, agradecerla o compartirla con alguien cercano",
            "Restarle importancia de inmediato sin disfrutarla",
            "Preocuparte por cuándo terminará",
        ],
        0,
        "Reconocer y compartir los momentos agradables ayuda a anclar el bienestar.",
    ),
    _q(
        "¿Qué emoción suele aparecer ante algo totalmente inesperado?",
        [
            "Sorpresa",
            "Gratitud habitual",
            "Culpa antigua",
        ],
        0,
        "La sorpresa surge ante lo imprevisto o novedoso y ayuda a reorientar la atención.",
    ),
    _q(
        "Si sientes rechazo o repulsión ante un olor desagradable o algo que choca con tus límites, ¿qué emoción es?",
        [
            "Asco",
            "Alegría",
            "Sorpresa serena",
        ],
        0,
        "El asco es una emoción de rechazo/protección frente a estímulos o situaciones que resultan repulsivas.",
    ),
    _q(
        "¿Qué es una emoción básica?",
        [
            "Una respuesta natural del cuerpo y la mente ante situaciones o pensamientos",
            "Un defecto de carácter que hay que eliminar",
            "Una regla matemática fija",
        ],
        0,
        "Las emociones son respuestas humanas naturales que nos dan información sobre lo que vivimos.",
    ),
    _q(
        "Cuando agradeces a alguien por haberte ayudado, ¿qué emoción estás viviendo?",
        [
            "Gratitud",
            "Enojo intenso",
            "Miedo",
        ],
        0,
        "La gratitud reconoce el valor de un apoyo, detalle o experiencia favorable.",
    ),
    _q(
        "¿Por qué ponerle nombre a lo que sientes ('tengo miedo', 'siento vergüenza', 'estoy agradecido') ayuda?",
        [
            "Porque da claridad y permite elegir mejor cómo cuidarte",
            "Porque hace que desaparezca mágicamente sin hacer nada",
            "Porque impide conversar con otras personas",
        ],
        0,
        "Nombrar la emoción ayuda a entender qué ocurre y qué tipo de cuidado conviene.",
    ),
]

PREGUNTAS_NORMAL = [
    _q(
        "Un amigo cancela a última hora; sientes hombros tensos y dices 'no importa, da igual' aunque te dolió. ¿Qué suele haber ahí?",
        [
            "Tristeza o frustración contenida detrás de una aparente indiferencia",
            "Ausencia total de reacción emocional",
            "Alegría disfrazada de tensión",
        ],
        0,
        "A veces se responde con indiferencia para protegerse cuando duele o frustra una situación.",
    ),
    _q(
        "¿En qué consiste el ejercicio de anclaje sensorial 5-4-3-2-1?",
        [
            "Contar 5 pendientes y 1 excusa",
            "Volver la atención al entorno presente mediante los sentidos para bajar el ruido mental",
            "Planear toda la semana en 10 segundos",
        ],
        1,
        "Conectar con los sentidos ayuda a anclar la atención al presente cuando la mente se acelera.",
    ),
    _q(
        "¿Cuál es una diferencia útil entre 'culpa' y 'vergüenza'?",
        [
            "La culpa suele enfocarse en una acción o conducta ('hice algo mal'); la vergüenza suele sentirse más como un juicio global sobre uno mismo ('soy malo/ridículo')",
            "Son exactamente lo mismo en psicología y nunca tienen matices distintos",
            "La vergüenza solo ocurre cuando estás solo",
        ],
        0,
        "Distinguir entre revisar una acción (culpa) y juzgar el propio valor global (vergüenza) ayuda a cuidarte mejor.",
    ),
    _q(
        "Ante un pico alto de miedo o ansiedad, ¿qué conviene priorizar en los primeros minutos?",
        [
            "Tomar decisiones definitivas sobre el futuro",
            "Estabilizar primero respiración y cuerpo antes de analizar problemas complejos",
            "Acelerar aún más para terminar rápido",
        ],
        1,
        "Regular la activación corporal primero facilita pensar con mayor claridad después.",
    ),
    _q(
        "¿Qué es la 'rumiación' mental?",
        [
            "Dar vueltas repetitivas a un problema o error sin llegar a soluciones útiles",
            "Dormir profundamente durante ocho horas",
            "Celebrar un logro con calma",
        ],
        0,
        "La rumiación consiste en repetir pensamientos de forma circular, lo que suele aumentar el agotamiento.",
    ),
    _q(
        "Si sientes culpa por descansar cuando estás agotado, ¿qué perspectiva es más equilibrada?",
        [
            "El descanso es necesario para sostener el bienestar; descansar no es pereza",
            "Nunca debes descansar si queda algo por hacer",
            "Sentir culpa demuestra que descansar está mal",
        ],
        0,
        "El descanso es una necesidad biológica y emocional, no una falta de compromiso.",
    ),
    _q(
        "¿Qué significa 'validar una emoción'?",
        [
            "Aceptar que tiene sentido sentirla dado lo que estás viviendo, sin necesidad de aprobar conductas dañinas",
            "Estar de acuerdo con todo pensamiento catastrófico",
            "Decir que el otro exagera",
        ],
        0,
        "Validar reconoce la experiencia emocional sin juzgarla ni confundirla con actuar sin límites.",
    ),
    _q(
        "Cuando sientes asco o rechazo moral ante una falta de respeto, ¿qué respuesta suele ser saludable?",
        [
            "Reconocer el límite que se cruzó y apartarte o poner un límite claro con serenidad",
            "Quedarte atrapado reviviendo la escena sin hacer nada",
            "Perder el control y lastimar",
        ],
        0,
        "El rechazo puede orientar a poner límites sanos y alejarte de lo que daña tus valores o bienestar.",
    ),
    _q(
        "Tras una sorpresa que descoloca tus planes del día, ¿qué suele ayudar más?",
        [
            "Tomar un respiro breve para asimilar el hecho antes de reaccionar",
            "Exigirte tener todo resuelto al segundo",
            "Negar por completo lo que ocurrió",
        ],
        0,
        "Dar un breve margen para asimilar lo inesperado facilita responder con más calma.",
    ),
    _q(
        "Si alguien te dice 'me siento abrumado con todo', ¿qué respuesta suele ser más empática?",
        [
            "'Eso no es nada, yo tengo más cosas'",
            "'Tiene sentido que te sientas así con tanto encima; ¿quieres que lo ordenemos paso a paso o solo desahogarte?'",
            "'Deja de sentir eso y ya'",
        ],
        1,
        "Validar y preguntar qué necesita la persona (desahogo u orden) respeta su momento.",
    ),

    _q(
        "Antes de una conversación importante, notas inquietud y pensamientos repetitivos. ¿Qué paso puede ayudarte a prepararte sin intentar controlar todo?",
        [
            "Identificar el objetivo principal y pensar en una idea clara que quieras comunicar",
            "Ensayar mentalmente todas las respuestas posibles durante horas",
            "Cancelar automáticamente la conversación",
        ],
        0,
        "Preparar un objetivo realista ayuda a enfocar la atención sin alimentar la preocupación por cada detalle.",
    ),
    _q(
        "Una persona está decepcionada porque no obtuvo el resultado esperado, pero también reconoce que aprendió algo. ¿Qué describe mejor esta experiencia?",
        [
            "La presencia simultánea de decepción y aprendizaje o esperanza",
            "La ausencia completa de emociones",
            "Una contradicción que necesariamente debe eliminarse",
        ],
        0,
        "Es posible experimentar emociones distintas ante una misma situación y reconocer varios aspectos de ella.",
    ),
    _q(
        "¿Qué diferencia hay entre una emoción y una interpretación de lo ocurrido?",
        [
            "La emoción es una respuesta afectiva; la interpretación es el significado que atribuimos a la situación",
            "La interpretación siempre es un hecho comprobado",
            "Las emociones y los hechos son exactamente lo mismo",
        ],
        0,
        "Separar lo que ocurrió, lo que pensamos y lo que sentimos facilita comprender una experiencia.",
    ),
    _q(
        "Si una crítica te molesta, ¿qué pregunta puede ayudarte a valorar si contiene información útil?",
        [
            "¿Qué parte concreta puedo comprobar y qué parte es solo una opinión?",
            "¿Cómo puedo demostrar que toda crítica es falsa?",
            "¿Por qué debería aceptar cualquier comentario sin revisarlo?",
        ],
        0,
        "Examinar la evidencia permite aprovechar comentarios útiles sin asumir que toda opinión es verdadera.",
    ),
    _q(
        "¿Qué caracteriza a la escucha activa durante una conversación emocional?",
        [
            "Prestar atención, resumir lo entendido y preguntar antes de dar consejos",
            "Interrumpir para contar una experiencia propia",
            "Preparar una respuesta mientras la otra persona sigue hablando",
        ],
        0,
        "La escucha activa comunica interés y permite comprobar que se comprendió el mensaje.",
    ),
    _q(
        "Cuando una emoción cambia de intensidad durante el día, ¿qué conclusión es más razonable?",
        [
            "Las emociones pueden variar según el contexto, las necesidades y las experiencias",
            "La primera emoción que aparece debe durar todo el día",
            "Cambiar de emoción significa que la emoción anterior era falsa",
        ],
        0,
        "Las emociones son dinámicas y pueden cambiar cuando cambia la situación o nuestra interpretación.",
    ),
    _q(
        "¿Cuál es un ejemplo de pensamiento flexible ante un error?",
        [
            "Me equivoqué en esta tarea; puedo revisar qué falló y probar otra estrategia",
            "Si cometí un error, todo lo que hago está mal",
            "No debo volver a intentarlo para evitar cualquier equivocación",
        ],
        0,
        "El pensamiento flexible reconoce el error como información concreta y permite buscar alternativas.",
    ),
    _q(
        "Un compañero parece distante y no responde como esperabas. ¿Qué opción evita sacar conclusiones precipitadas?",
        [
            "Considerar varias explicaciones y preguntarle con respeto si ocurre algo",
            "Concluir de inmediato que está enfadado contigo",
            "Difundir una suposición sobre sus motivos",
        ],
        0,
        "Considerar alternativas y preguntar directamente reduce los malentendidos.",
    ),
    _q(
        "¿Para qué sirve reconocer las señales corporales asociadas a una emoción?",
        [
            "Para detectar antes cómo nos sentimos y elegir una respuesta adecuada",
            "Para diagnosticar por cuenta propia cualquier problema de salud",
            "Para impedir que el cuerpo tenga reacciones naturales",
        ],
        0,
        "Las señales corporales pueden dar pistas tempranas sobre nuestro estado emocional.",
    ),
    _q(
        "Si necesitas decir que no a una petición, ¿qué respuesta combina respeto y claridad?",
        [
            "Agradecer que te lo pidan y expresar con claridad que no puedes o no quieres hacerlo",
            "Aceptar aunque no quieras y guardar resentimiento",
            "Responder con insultos para evitar que vuelvan a preguntar",
        ],
        0,
        "Un límite claro puede expresarse con respeto, sin justificarte excesivamente ni atacar a la otra persona.",
    ),
]

PREGUNTAS_DIFICIL = [
    _q(
        "Alguien recibe un ascenso deseado y siente alegría genuina junto a temor intenso a ser descubierto como 'un fraude'. ¿Qué fenómeno describe mejor esto?",
        [
            "Emoción compuesta con componente de síndrome del impostor",
            "Anhedonia total",
            "Enojo proyectado sin alegría",
        ],
        0,
        "Es común mezclar alegría o logro con el miedo a no estar a la altura (síndrome del impostor).",
    ),
    _q(
        "Decir 'Cuando no avisas que llegarás tarde me siento preocupada y poco considerada; me gustaría que acordemos avisar' es un ejemplo de:",
        [
            "Comunicación asertiva (hecho, emoción y petición clara)",
            "Evitación pasivo-agresiva",
            "Minimización emocional",
        ],
        0,
        "La asertividad expresa el impacto emocional y formula una petición concreta sin descalificar.",
    ),
    _q(
        "¿Por qué la 'catastrofización' intensifica el miedo y la ansiedad?",
        [
            "Porque anticipa el peor escenario posible como probable o inminente, disparando la alarma",
            "Porque evalúa probabilidades con neutralidad absoluta",
            "Porque relaja el sistema nervioso de inmediato",
        ],
        0,
        "Imaginar catástrofes activa la respuesta de amenaza aunque el escenario sea incierto o poco probable.",
    ),
    _q(
        "¿Qué es la 'ambivalencia emocional'?",
        [
            "Sentir emociones opuestas o en tensión al mismo tiempo ante una misma situación (por ejemplo, querer cambiar y temer lo desconocido)",
            "No sentir ninguna emoción durante meses",
            "Cambiar de opinión por capricho sin motivo",
        ],
        0,
        "La ambivalencia es sentir dos impulsos o emociones encontradas a la vez, algo muy frecuente en cambios vitales.",
    ),
    _q(
        "En una discusión, alguien dice 'Tú nunca me escuchas' y el otro responde 'Y tú siempre exageras'. ¿Qué patrón dificulta el encuentro?",
        [
            "Generalizaciones absolutas ('nunca', 'siempre') y defensa reactiva que bloquean el diálogo",
            "Escucha activa con preguntas abiertas",
            "Acuerdo mutuo sobre límites",
        ],
        0,
        "Las generalizaciones extremas y la defensividad suelen escalar el conflicto en lugar de aclararlo.",
    ),
    _q(
        "¿Qué diferencia hay entre 'aceptación emocional' y 'resignación pasiva'?",
        [
            "La aceptación reconoce lo que hoy es real sin pelear contra el hecho presente; la resignación asume que nada puede cambiarse ni cuidarse",
            "Son exactamente iguales en todos los casos",
            "La aceptación significa estar feliz con el dolor",
        ],
        0,
        "Aceptar lo presente permite actuar con lucidez; resignarse implica rendirse ante toda posibilidad de mejora o apoyo.",
    ),
    _q(
        "Si una persona reprime sistemáticamente el enojo y la tristeza para 'quedar bien con todos', ¿qué suele ocurrir con el tiempo?",
        [
            "Puede aparecer agotamiento emocional, resentimiento acumulado o explosiones desproporcionadas ante algo menor",
            "Elimina por completo el estrés de por vida",
            "Garantiza relaciones siempre sanas sin límites",
        ],
        0,
        "Reprimir emociones de forma constante suele acumular tensión o resentimiento que emerge después.",
    ),
    _q(
        "¿Qué es el 'sesgo de negatividad' en el procesamiento emocional?",
        [
            "La tendencia humana a prestar más peso y atención a las amenazas, críticas o pérdidas que a los aspectos positivos",
            "Ver todo de color rosa sin notar riesgos",
            "Recordar solo los momentos felices",
        ],
        0,
        "El sesgo de negatividad hace que una crítica o dificultad pese más que varios aciertos.",
    ),
    _q(
        "¿Qué caracteriza a la 'regulación emocional adaptativa' frente a la evitación constante?",
        [
            "Regular la intensidad de la emoción y responder según valores y contexto, sin huir de toda experiencia difícil",
            "Bloquear cualquier sensación corporal mediante distracciones extremas todo el día",
            "Juzgarse severamente cada vez que aparece una emoción incómoda",
        ],
        0,
        "La regulación adaptativa modula la respuesta sin negar lo que ocurre ni actuar de forma impulsiva.",
    ),
    _q(
        "Cuando un malestar profundo, culpa abrumadora o desesperanza persiste durante semanas y afecta el sueño, el ánimo o el funcionamiento diario, ¿cuál es el paso más adecuado?",
        [
            "Buscar acompañamiento profesional de salud mental y apoyo en la red cercana",
            "Aislarse por completo y exigirse aguantar en silencio",
            "Asumir que no existe ayuda útil",
        ],
        0,
        "Pedir ayuda profesional y apoyo cercano es fundamental cuando el malestar se sostiene o pesa en el día a día.",
    ),

    _q(
        "En un equipo, una persona se siente orgullosa del resultado y a la vez incómoda porque recibió más reconocimiento que sus compañeros. ¿Qué habilidad ayudaría a comprender esa mezcla?",
        [
            "Reconocer emociones simultáneas y explorar los valores que expresa cada una",
            "Elegir una emoción y negar que exista la otra",
            "Suponer que sentir orgullo elimina la posibilidad de empatía",
        ],
        0,
        "La reflexión emocional permite reconocer sentimientos simultáneos y relacionarlos con valores como el mérito y la justicia.",
    ),
    _q(
        "¿Qué distingue una necesidad emocional de una estrategia para satisfacerla?",
        [
            "La necesidad es aquello importante que buscamos; la estrategia es una de varias maneras posibles de atenderla",
            "La necesidad y la estrategia son siempre idénticas",
            "Una estrategia concreta debe funcionar para todas las personas",
        ],
        0,
        "Distinguir ambas permite buscar alternativas cuando una estrategia no funciona.",
    ),
    _q(
        "Una persona interpreta que no la invitaron a una actividad porque nadie la aprecia, aunque no conoce el motivo. ¿Qué proceso conviene revisar?",
        [
            "La inferencia sobre las intenciones ajenas y la evidencia disponible",
            "La memoria de los hechos confirmados únicamente",
            "La capacidad de identificar colores",
        ],
        0,
        "Revisar las conclusiones y buscar datos evita convertir una hipótesis dolorosa en un hecho.",
    ),
    _q(
        "¿Qué significa practicar la autocompasión después de cometer un error?",
        [
            "Tratarse con comprensión, reconocer la responsabilidad y pensar cómo reparar o aprender",
            "Negar el error y responsabilizar siempre a otras personas",
            "Exigirse perfección para compensarlo",
        ],
        0,
        "La autocompasión combina amabilidad hacia uno mismo con responsabilidad y aprendizaje.",
    ),
    _q(
        "En un desacuerdo, ambas personas describen el mismo hecho de manera distinta. ¿Cuál es el primer paso para acercar perspectivas?",
        [
            "Separar los hechos observables de las interpretaciones y escuchar cómo lo vivió cada persona",
            "Decidir quién tiene la personalidad correcta",
            "Insistir en que solo una experiencia puede ser válida",
        ],
        0,
        "Distinguir hechos e interpretaciones abre espacio para comprender las perspectivas sin invalidarlas.",
    ),
    _q(
        "¿Qué caracteriza a una disculpa que busca reparar una relación?",
        [
            "Reconocer la conducta concreta, asumir su impacto y proponer un cambio realista",
            "Decir 'perdón si te ofendiste' sin reconocer nada",
            "Exigir que la otra persona olvide inmediatamente lo ocurrido",
        ],
        0,
        "Una disculpa responsable reconoce el impacto y se acompaña de acciones para evitar repetir el daño.",
    ),
    _q(
        "¿Qué es la tolerancia a la incertidumbre en el ámbito emocional?",
        [
            "Aceptar que no siempre podemos conocer o controlar el resultado y actuar con la información disponible",
            "Asegurar que todo saldrá exactamente como deseamos",
            "Evitar cualquier decisión hasta tener certeza absoluta",
        ],
        0,
        "Tolerar la incertidumbre permite avanzar con prudencia aunque no existan garantías completas.",
    ),
    _q(
        "Una persona se siente irritada cada vez que recibe una tarea nueva, pero también está muy cansada. ¿Qué análisis sería más completo?",
        [
            "Considerar tanto el evento desencadenante como el cansancio y otras necesidades no atendidas",
            "Atribuir toda la reacción a un defecto de carácter",
            "Ignorar el contexto y analizar solo la última tarea",
        ],
        0,
        "Las reacciones emocionales suelen depender de varios factores, incluidos el contexto y el nivel de energía.",
    ),
    _q(
        "¿Qué diferencia existe entre empatía y acuerdo?",
        [
            "La empatía intenta comprender la experiencia ajena; estar de acuerdo implica compartir una opinión o decisión",
            "Empatizar obliga a aprobar cualquier conducta",
            "No se puede comprender a alguien si se piensa distinto",
        ],
        0,
        "Es posible comprender cómo se siente alguien y mantener una opinión o un límite diferente.",
    ),
    _q(
        "¿Qué puede ayudar a detectar un patrón emocional que se repite en distintas situaciones?",
        [
            "Registrar contexto, pensamientos, sensaciones, emociones y respuestas a lo largo del tiempo",
            "Recordar únicamente el momento más intenso",
            "Buscar una explicación única sin observar otros casos",
        ],
        0,
        "Observar varios episodios permite identificar desencadenantes y respuestas frecuentes con mayor precisión.",
    ),
    _q(
        "Cuando dos valores importantes entran en conflicto, ¿qué proceso puede orientar una decisión?",
        [
            "Aclarar qué valor representa cada opción y evaluar sus consecuencias con calma",
            "Elegir siempre la opción que evite cualquier incomodidad inmediata",
            "Ignorar los valores y decidir por presión externa",
        ],
        0,
        "La reflexión sobre valores y consecuencias ayuda a tomar decisiones coherentes en situaciones complejas.",
    ),
    _q(
        "¿Qué indica una respuesta emocional desproporcionada respecto al hecho inmediato?",
        [
            "Puede haber otros factores acumulados o recuerdos asociados que conviene explorar",
            "Demuestra por sí sola que la persona está actuando de mala fe",
            "Confirma que el hecho actual explica absolutamente todo",
        ],
        0,
        "El contexto acumulado puede influir en la intensidad de una reacción, por lo que conviene explorar sin juzgar.",
    ),
    _q(
        "¿Cuál es una forma útil de responder a una emoción que parece contradictoria con tus objetivos?",
        [
            "Reconocerla, investigar qué necesidad señala y elegir una conducta alineada con tus valores",
            "Obedecer automáticamente cualquier impulso",
            "Castigarte por haber sentido algo inesperado",
        ],
        0,
        "Sentir una emoción no obliga a actuar según ella; se puede escuchar su mensaje y elegir la conducta.",
    ),
    _q(
        "¿Qué aporta la perspectiva temporal al evaluar una preocupación intensa?",
        [
            "Preguntarte qué importancia podría tener el asunto después de un tiempo, sin minimizar lo que sientes ahora",
            "Afirmar que nada importa porque todo pasa",
            "Evitar atender cualquier problema presente",
        ],
        0,
        "La perspectiva temporal puede ampliar el análisis sin invalidar la emoción actual.",
    ),
    _q(
        "En una conversación difícil, ¿por qué conviene formular preguntas abiertas en lugar de asumir motivos?",
        [
            "Porque permiten conocer la perspectiva de la otra persona y reducen interpretaciones precipitadas",
            "Porque obligan a la otra persona a aceptar nuestra postura",
            "Porque eliminan cualquier desacuerdo automáticamente",
        ],
        0,
        "Las preguntas abiertas facilitan información y comprensión, aunque no garantizan que ambas personas estén de acuerdo.",
    ),
    _q(
        "¿Qué es la flexibilidad psicológica aplicada a las emociones?",
        [
            "Mantener contacto con la experiencia presente y ajustar la conducta de acuerdo con los valores y el contexto",
            "Cambiar de valores cada vez que aparece una emoción incómoda",
            "Evitar sentir emociones que interfieran con los planes",
        ],
        0,
        "La flexibilidad psicológica permite responder de forma consciente sin quedar dominado por la emoción del momento.",
    ),
    _q(
        "Una persona apoya a un amigo, pero empieza a sentirse agotada por asumir todos sus problemas. ¿Qué equilibrio necesita?",
        [
            "Mantener la empatía y establecer límites realistas sobre el apoyo que puede ofrecer",
            "Abandonar todas sus propias necesidades para demostrar cariño",
            "Culpar al amigo por cada emoción que aparece",
        ],
        0,
        "Acompañar a alguien no exige asumir toda su carga; los límites también protegen la relación.",
    ),
    _q(
        "¿Cómo se puede evaluar si una estrategia de regulación emocional está funcionando?",
        [
            "Observar si ayuda a actuar con mayor claridad y coherencia, considerando el contexto y sus efectos",
            "Medirla solo por si elimina la emoción de inmediato",
            "Usarla siempre aunque empeore la situación",
        ],
        0,
        "Una estrategia útil no necesariamente elimina la emoción; ayuda a responder de manera más consciente y adecuada.",
    ),
    _q(
        "¿Qué respuesta refleja pensamiento dialéctico ante dos ideas que parecen opuestas?",
        [
            "Explorar qué parte de verdad puede haber en ambas y cómo integrarlas sin simplificar la situación",
            "Suponer que una idea debe ser totalmente falsa",
            "Evitar analizar las diferencias",
        ],
        0,
        "El pensamiento dialéctico permite sostener matices y reconocer que dos perspectivas pueden contener elementos válidos.",
    ),
    _q(
        "Cuando una dificultad emocional supera los recursos personales disponibles, ¿qué decisión muestra buen juicio?",
        [
            "Pedir apoyo a personas de confianza y, si el malestar persiste o afecta la vida diaria, buscar orientación profesional",
            "Aislarse porque pedir ayuda significa fracasar",
            "Esperar indefinidamente sin comunicar lo que ocurre",
        ],
        0,
        "Reconocer los límites propios y buscar apoyo es una forma responsable de cuidar el bienestar.",
    ),
]

MINIJUEGOS_EMOCIONES = {
    "facil": {
        "titulo": "Fácil (10 preguntas) — Reconocimiento y cuidado básico",
        "icono": "🌱",
        "descripcion": "Identifica emociones cotidianas y pasos sencillos para cuidar tu bienestar.",
        "preguntas": PREGUNTAS_FACIL,
    },
    "media": {
        "titulo": "Normal (20 preguntas) — Matices y regulación emocional",
        "icono": "⚖️",
        "descripcion": "Distingue matices emocionales, señales corporales, validación y estrategias prácticas.",
        "preguntas": PREGUNTAS_NORMAL,
    },
    "dificil": {
        "titulo": "Difícil (30 preguntas) — Emociones compuestas y empatía profunda",
        "icono": "🧩",
        "descripcion": "Analiza combinaciones emocionales, asertividad, sesgos cognitivos y acompañamiento.",
        "preguntas": PREGUNTAS_DIFICIL,
    },
}

TEMA_LUMI = {
    "fondo": "#E5DFEE",
    "tarjeta": "#EFEBF5",
    "suave": "#E8E2F0",
    "acento": "#583D8A",
    "acento_hover": "#432E6B",
    "texto_acento": "#EFEBF5",
    "texto": "#241F2E",
    "texto_suave": "#534A66",
    "borde": "#C5B9D9",
    "adorno": "#CFC5E0",
    "icono": "✨",
    "emojis_fondo": ["✨", "💜", "🌟", "🫧", "🕊️"],
    "patron": "estelas",
}

TEMA_JUEGOS = {
    "fondo": "#E4EAE6",
    "tarjeta": "#EFF3F0",
    "suave": "#E7ECE8",
    "acento": "#2D5F5D",
    "acento_hover": "#214746",
    "texto_acento": "#EFF3F0",
    "texto": "#1F2B2A",
    "texto_suave": "#4A5D5C",
    "borde": "#BDCAC9",
    "adorno": "#C8D4D3",
    "icono": "🎮",
    "emojis_fondo": ["🎮", "🧩", "🎯", "💡", "🌱"],
    "patron": "anillos",
}

TEMA_HISTORIAL = {
    "fondo": "#E2E5E9",
    "tarjeta": "#ECEEF1",
    "suave": "#E5E8EC",
    "acento": "#3A4454",
    "acento_hover": "#272F3B",
    "texto_acento": "#ECEEF1",
    "texto": "#20252D",
    "texto_suave": "#505966",
    "borde": "#C0C6D0",
    "adorno": "#CCD1D9",
    "icono": "📓",
    "emojis_fondo": ["📓", "🗓️", "📌", "🌱", "✨"],
    "patron": "lineas",
}


def cargar_registros() -> list[dict]:
    if not HISTORIAL_EMOCIONES.exists():
        return []
    try:
        data = json.loads(HISTORIAL_EMOCIONES.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def guardar_emocion(
    emocion: str,
    nivel_etiqueta: str,
    intensidad: int,
    nota: str,
    respuestas: list[dict],
) -> dict:
    registros = cargar_registros()
    entrada = {
        "fecha_hora": datetime.now().isoformat(timespec="seconds"),
        "emocion": emocion.strip().lower(),
        "nivel": nivel_etiqueta,
        "intensidad": intensidad,
        "nota": nota.strip(),
        "cuestionario": respuestas,
    }
    registros.append(entrada)
    HISTORIAL_EMOCIONES.write_text(
        json.dumps(registros, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return entrada


def calcular_nivel_desde_puntaje(clave_emocion: str, puntaje_total: int) -> dict:
    config = CATALOGO_EMOCIONES[clave_emocion]
    if puntaje_total <= 8:
        return config["niveles"]["bajo"]
    if puntaje_total <= 12:
        return config["niveles"]["medio"]
    return config["niveles"]["alto"]


def dibujar_fondo_personalizado(
    canvas: tk.Canvas, tema: dict, patron: str, emojis: list[str]
) -> None:
    canvas.delete("patron_fondo")
    ancho = max(canvas.winfo_width(), 920)
    alto = max(canvas.winfo_height(), 640)
    color_adorno = tema["adorno"]

    if patron == "ondas":
        for fila in range(6):
            y_base = 55 + fila * (alto / 5.5)
            puntos = []
            for x in range(0, ancho + 24, 24):
                y = y_base + math.sin((x / 95.0) + fila * 0.8) * 14
                puntos.extend([x, y])
            if len(puntos) >= 4:
                canvas.create_line(
                    puntos,
                    fill=color_adorno,
                    width=2,
                    smooth=True,
                    tags="patron_fondo",
                )

    elif patron == "lluvia":
        paso_x = 72
        paso_y = 78
        for fila in range(-1, alto // paso_y + 2):
            for col in range(-1, ancho // paso_x + 2):
                x0 = col * paso_x + (fila % 2) * 26
                y0 = fila * paso_y
                canvas.create_line(
                    x0,
                    y0,
                    x0 - 8,
                    y0 + 22,
                    fill=color_adorno,
                    width=2,
                    capstyle=tk.ROUND,
                    tags="patron_fondo",
                )

    elif patron == "pulso":
        for fila in range(5):
            y_c = 70 + fila * (alto / 4.8)
            puntos = []
            for x in range(0, ancho + 40, 40):
                desplaz = -14 if (x // 40 + fila) % 2 == 0 else 14
                puntos.extend([x, y_c + desplaz])
            if len(puntos) >= 4:
                canvas.create_line(
                    puntos,
                    fill=color_adorno,
                    width=2,
                    tags="patron_fondo",
                )

    elif patron == "anillos":
        centros = [
            (ancho * 0.16, alto * 0.25),
            (ancho * 0.84, alto * 0.72),
            (ancho * 0.50, alto * 0.50),
        ]
        for cx, cy in centros:
            for radio in (45, 95, 145):
                canvas.create_oval(
                    cx - radio,
                    cy - radio,
                    cx + radio,
                    cy + radio,
                    outline=color_adorno,
                    width=2,
                    tags="patron_fondo",
                )

    elif patron == "rayos":
        cx = ancho * 0.82
        cy = alto * 0.22
        for angulo_deg in range(0, 360, 30):
            rad = math.radians(angulo_deg)
            r_inicio = 38
            r_fin = 115 if angulo_deg % 60 == 0 else 82
            x1 = cx + math.cos(rad) * r_inicio
            y1 = cy + math.sin(rad) * r_inicio
            x2 = cx + math.cos(rad) * r_fin
            y2 = cy + math.sin(rad) * r_fin
            canvas.create_line(
                x1,
                y1,
                x2,
                y2,
                fill=color_adorno,
                width=2,
                capstyle=tk.ROUND,
                tags="patron_fondo",
            )

    elif patron == "estelas":
        for i in range(18):
            cx = ((i * 197) % max(ancho - 60, 120)) + 30
            cy = ((i * 131) % max(alto - 60, 120)) + 30
            r = 8 + (i % 3) * 5
            canvas.create_oval(
                cx - r,
                cy - r,
                cx + r,
                cy + r,
                outline=color_adorno,
                width=2,
                tags="patron_fondo",
            )

    else:
        for y in range(36, alto, 44):
            canvas.create_line(
                24,
                y,
                ancho - 24,
                y,
                fill=color_adorno,
                width=1,
                tags="patron_fondo",
            )

    if emojis:
        paso_ex = 155
        paso_ey = 145
        idx = 0
        for fila in range(0, alto // paso_ey + 1):
            for col in range(0, ancho // paso_ex + 1):
                ex = 48 + col * paso_ex + ((fila % 2) * 52)
                ey = 44 + fila * paso_ey
                if ex < ancho - 20 and ey < alto - 20:
                    emoji = emojis[idx % len(emojis)]
                    tam = 14 if (idx % 3 == 0) else 12
                    canvas.create_text(
                        ex,
                        ey,
                        text=emoji,
                        font=("Segoe UI Emoji", tam),
                        tags="patron_fondo",
                    )
                    idx += 1


class AppEmocionesDesktop:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Espacio de Emociones & Lumi")
        self.root.geometry("1180x840")
        self.root.minsize(980, 680)

        self.client = None
        self.chat = None
        self.api_key_configurada = obtener_api_key()

        self.pestana_a_clave: dict[str, str] = {}
        self.pestana_a_tema: dict[str, dict] = {}
        self.pestana_lumi_id: str = ""
        self.pestana_juegos_id: str = ""
        self.pestana_historial_id: str = ""

        num_preguntas = 5
        self.vars_por_emocion: dict[str, list[tk.IntVar]] = {
            clave: [tk.IntVar(value=0) for _ in range(num_preguntas)]
            for clave in CATALOGO_EMOCIONES
        }
        self.notas_por_emocion: dict[str, tk.StringVar] = {
            clave: tk.StringVar() for clave in CATALOGO_EMOCIONES
        }
        self.resultados_texto: dict[str, scrolledtext.ScrolledText] = {}

        self.dificultad_juego_var = tk.StringVar(value="facil")
        self.indice_pregunta_juego = 0
        self.puntaje_juego = 0
        self.respondida_actual = False
        self.opcion_elegida_juego = tk.IntVar(value=0)

        self._configurar_estilos()
        self._construir_interfaz()
        self._conectar_lumi()
        self._refrescar_historial()
        self._cargar_pregunta_minijuego(reiniciar_puntaje=True)

        primera_tab = self.notebook.tabs()[0]
        self._aplicar_ambiente_pestana(primera_tab)

    def _configurar_estilos(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("TNotebook", background="#E2E5E9", borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            font=("Segoe UI", 9, "bold"),
            padding=(9, 6),
            background="#D4D9DF",
            foreground="#2B323B",
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", "#ECEEF1")],
            foreground=[("selected", "#1A2026")],
        )

        for clave, datos in CATALOGO_EMOCIONES.items():
            self._registrar_estilo_tema(f"Emo_{clave}", datos["tema"])
        self._registrar_estilo_tema("Lumi", TEMA_LUMI)
        self._registrar_estilo_tema("Juegos", TEMA_JUEGOS)
        self._registrar_estilo_tema("Hist", TEMA_HISTORIAL)

    def _registrar_estilo_tema(self, prefijo: str, tema: dict) -> None:
        style = ttk.Style()
        style.configure(f"{prefijo}.TFrame", background=tema["fondo"])
        style.configure(f"{prefijo}.Card.TFrame", background=tema["tarjeta"])
        style.configure(
            f"{prefijo}.HeroTitle.TLabel",
            background=tema["tarjeta"],
            foreground=tema["acento"],
            font=("Segoe UI", 14, "bold"),
        )
        style.configure(
            f"{prefijo}.HeroSub.TLabel",
            background=tema["tarjeta"],
            foreground=tema["texto_suave"],
            font=("Segoe UI", 10),
        )
        style.configure(
            f"{prefijo}.CardTitle.TLabel",
            background=tema["tarjeta"],
            foreground=tema["acento"],
            font=("Segoe UI", 11, "bold"),
        )
        style.configure(
            f"{prefijo}.Text.TLabel",
            background=tema["tarjeta"],
            foreground=tema["texto"],
            font=("Segoe UI", 10),
        )
        style.configure(
            f"{prefijo}.TRadiobutton",
            background=tema["tarjeta"],
            foreground=tema["texto"],
            font=("Segoe UI", 10),
        )
        style.map(
            f"{prefijo}.TRadiobutton",
            background=[("active", tema["suave"])],
        )
        style.configure(
            f"{prefijo}.Btn.TButton",
            background=tema["acento"],
            foreground=tema["texto_acento"],
            font=("Segoe UI", 10, "bold"),
            padding=(12, 7),
        )
        style.map(
            f"{prefijo}.Btn.TButton",
            background=[("active", tema["acento_hover"])],
        )

    def _prefijo_de_tema(self, tema: dict) -> str:
        for clave, datos in CATALOGO_EMOCIONES.items():
            if datos["tema"] is tema:
                return f"Emo_{clave}"
        if tema is TEMA_LUMI:
            return "Lumi"
        if tema is TEMA_JUEGOS:
            return "Juegos"
        return "Hist"

    def _crear_lienzo_con_contenido(
        self, contenedor_tab: ttk.Frame, tema: dict, patron: str, emojis: list[str]
    ) -> ttk.Frame:
        canvas = tk.Canvas(
            contenedor_tab,
            bg=tema["fondo"],
            highlightthickness=0,
            bd=0,
        )
        canvas.pack(fill="both", expand=True)

        interior = ttk.Frame(canvas, style=f"{self._prefijo_de_tema(tema)}.TFrame")
        ventana_id = canvas.create_window(0, 0, window=interior, anchor="nw")

        def _ajustar(_event=None) -> None:
            ancho = canvas.winfo_width()
            alto = canvas.winfo_height()
            canvas.itemconfigure(ventana_id, width=ancho, height=alto)
            dibujar_fondo_personalizado(canvas, tema, patron, emojis)

        canvas.bind("<Configure>", _ajustar)
        return interior

    def _construir_interfaz(self) -> None:
        self.top_bar = tk.Frame(self.root, bg="#D7DCE2", padx=18, pady=10)
        self.top_bar.pack(fill="x")

        fila_titulo = tk.Frame(self.top_bar, bg="#D7DCE2")
        fila_titulo.pack(fill="x")
        self.top_bar_titulo_row = fila_titulo

        self.lbl_emoji_estado = tk.Label(
            fila_titulo,
            text="🌊",
            bg="#D7DCE2",
            font=("Segoe UI Emoji", 18),
        )
        self.lbl_emoji_estado.pack(side="left", padx=(0, 8))

        self.lbl_titulo_app = tk.Label(
            fila_titulo,
            text="Espacio de Emociones y Apoyo con Lumi",
            bg="#D7DCE2",
            fg="#1E252B",
            font=("Segoe UI", 16, "bold"),
        )
        self.lbl_titulo_app.pack(side="left")

        estado_texto = (
            "Lumi conectada (API Key configurada desde código)"
            if self.api_key_configurada
            else "Aviso: configura API_KEY_CODIGO o GEMINI_API_KEY en el código/.env para activar a Lumi"
        )
        self.lbl_sub_app = tk.Label(
            self.top_bar,
            text=estado_texto,
            bg="#D7DCE2",
            fg="#4A545E",
            font=("Segoe UI", 9, "italic"),
        )
        self.lbl_sub_app.pack(anchor="w", pady=(2, 0))

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=14, pady=(8, 14))
        self.notebook.bind("<<NotebookTabChanged>>", self._al_cambiar_pestana)

        for clave, datos in CATALOGO_EMOCIONES.items():
            tab = ttk.Frame(self.notebook, style=f"Emo_{clave}.TFrame")
            self.notebook.add(tab, text=f"{datos['icono']} {datos['nombre']}")
            tab_id = str(tab)
            self.pestana_a_clave[tab_id] = clave
            self.pestana_a_tema[tab_id] = datos["tema"]
            self._construir_apartado_emocion(tab, clave, datos)

        tab_juegos = ttk.Frame(self.notebook, style="Juegos.TFrame")
        self.notebook.add(tab_juegos, text="🎮 Minijuegos")
        self.pestana_juegos_id = str(tab_juegos)
        self.pestana_a_tema[self.pestana_juegos_id] = TEMA_JUEGOS
        self._construir_apartado_minijuegos(tab_juegos)

        tab_lumi = ttk.Frame(self.notebook, style="Lumi.TFrame")
        self.notebook.add(tab_lumi, text="✨ Lumi (IA)")
        self.pestana_lumi_id = str(tab_lumi)
        self.pestana_a_tema[self.pestana_lumi_id] = TEMA_LUMI
        self._construir_apartado_lumi(tab_lumi)

        tab_hist = ttk.Frame(self.notebook, style="Hist.TFrame")
        self.notebook.add(tab_hist, text="📓 Historial")
        self.pestana_historial_id = str(tab_hist)
        self.pestana_a_tema[self.pestana_historial_id] = TEMA_HISTORIAL
        self._construir_apartado_historial(tab_hist)

    def _construir_apartado_emocion(
        self, contenedor_tab: ttk.Frame, clave: str, datos: dict
    ) -> None:
        tema = datos["tema"]
        pref = f"Emo_{clave}"
        area = self._crear_lienzo_con_contenido(
            contenedor_tab, tema, datos["patron"], datos["emojis_fondo"]
        )
        area.configure(padding=14)

        banner = ttk.Frame(area, style=f"{pref}.Card.TFrame", padding=(14, 9))
        banner.pack(fill="x", pady=(0, 10))
        ttk.Label(
            banner,
            text=f"{datos['icono']} Apartado de {datos['nombre']} (5 preguntas de nivel)",
            style=f"{pref}.HeroTitle.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            banner,
            text=datos["lema"],
            style=f"{pref}.HeroSub.TLabel",
        ).pack(anchor="w")

        cuerpo = ttk.Frame(area, style=f"{pref}.TFrame")
        cuerpo.pack(fill="both", expand=True)
        cuerpo.columnconfigure(0, weight=1)
        cuerpo.columnconfigure(1, weight=1)
        cuerpo.rowconfigure(0, weight=1)

        tarjeta_izq = ttk.Frame(cuerpo, style=f"{pref}.Card.TFrame", padding=14)
        tarjeta_izq.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        ttk.Label(
            tarjeta_izq,
            text="Chequeo emocional (5 preguntas)",
            style=f"{pref}.CardTitle.TLabel",
        ).pack(anchor="w", pady=(0, 8))

        lienzo_preg = tk.Canvas(
            tarjeta_izq,
            bg=tema["tarjeta"],
            highlightthickness=0,
            bd=0,
        )
        scrollbar_preg = ttk.Scrollbar(
            tarjeta_izq, orient="vertical", command=lienzo_preg.yview
        )
        contenedor_preg = ttk.Frame(lienzo_preg, style=f"{pref}.Card.TFrame")

        contenedor_preg.bind(
            "<Configure>",
            lambda _e, c=lienzo_preg: c.configure(scrollregion=c.bbox("all")),
        )
        win_preg = lienzo_preg.create_window(0, 0, window=contenedor_preg, anchor="nw")
        lienzo_preg.bind(
            "<Configure>",
            lambda e, c=lienzo_preg, w=win_preg: c.itemconfigure(w, width=e.width),
        )
        lienzo_preg.configure(yscrollcommand=scrollbar_preg.set)

        lienzo_preg.pack(side="left", fill="both", expand=True)
        scrollbar_preg.pack(side="right", fill="y")

        for idx_p, (texto_pregunta, opciones) in enumerate(datos["preguntas"]):
            var = self.vars_por_emocion[clave][idx_p]
            var.set(0)
            bloque = ttk.Frame(contenedor_preg, style=f"{pref}.Card.TFrame")
            bloque.pack(fill="x", pady=(0, 8))

            ttk.Label(
                bloque,
                text=f"{idx_p + 1}. {texto_pregunta}",
                style=f"{pref}.CardTitle.TLabel",
                wraplength=440,
            ).pack(anchor="w", pady=(0, 2))

            for idx_op, (texto_op, _pts) in enumerate(opciones):
                ttk.Radiobutton(
                    bloque,
                    text=texto_op,
                    variable=var,
                    value=idx_op,
                    style=f"{pref}.TRadiobutton",
                ).pack(anchor="w", padx=(10, 0), pady=0)

        pie_izq = ttk.Frame(cuerpo, style=f"{pref}.Card.TFrame", padding=(14, 0, 14, 14))
        pie_izq.grid(row=1, column=0, sticky="ew", padx=(0, 8))

        ttk.Label(
            pie_izq,
            text="Nota breve (opcional):",
            style=f"{pref}.Text.TLabel",
        ).pack(anchor="w", pady=(4, 2))
        tk.Entry(
            pie_izq,
            textvariable=self.notas_por_emocion[clave],
            font=("Segoe UI", 10),
            bg=tema["suave"],
            fg=tema["texto"],
            relief="solid",
            bd=1,
        ).pack(fill="x", pady=(0, 10), ipady=3)

        ttk.Button(
            pie_izq,
            text=f"Evaluar {datos['nombre']} y ver consejos",
            style=f"{pref}.Btn.TButton",
            command=lambda c=clave: self._evaluar_emocion(c),
        ).pack(fill="x")

        tarjeta_der = ttk.Frame(cuerpo, style=f"{pref}.Card.TFrame", padding=14)
        tarjeta_der.grid(row=0, column=1, rowspan=2, sticky="nsew", padx=(8, 0))

        ttk.Label(
            tarjeta_der,
            text="Mensajes y consejos para este nivel",
            style=f"{pref}.CardTitle.TLabel",
        ).pack(anchor="w", pady=(0, 8))

        area_res = scrolledtext.ScrolledText(
            tarjeta_der,
            wrap=tk.WORD,
            font=("Segoe UI", 10),
            bg=tema["suave"],
            fg=tema["texto"],
            relief="solid",
            borderwidth=1,
            padx=12,
            pady=12,
            state="disabled",
        )
        area_res.pack(fill="both", expand=True)
        self.resultados_texto[clave] = area_res

        self._escribir_area_resultado(
            clave,
            f"Responde las 5 preguntas sobre {datos['nombre'].lower()} y pulsa el botón "
            "para calcular tu nivel, leer mensajes de acompañamiento y ver consejos prácticos.",
        )

    def _construir_apartado_minijuegos(self, contenedor_tab: ttk.Frame) -> None:
        pref = "Juegos"
        tema = TEMA_JUEGOS
        area = self._crear_lienzo_con_contenido(
            contenedor_tab, tema, tema["patron"], tema["emojis_fondo"]
        )
        area.configure(padding=14)

        banner = ttk.Frame(area, style=f"{pref}.Card.TFrame", padding=(14, 10))
        banner.pack(fill="x", pady=(0, 12))
        ttk.Label(
            banner,
            text="🎮 Minijuegos de Opción Múltiple sobre Emociones",
            style=f"{pref}.HeroTitle.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            banner,
            text="Fácil: 10 preguntas  •  Normal: 20 preguntas  •  Difícil: 30 preguntas con mayor complejidad.",
            style=f"{pref}.HeroSub.TLabel",
        ).pack(anchor="w")

        tarjeta = ttk.Frame(area, style=f"{pref}.Card.TFrame", padding=16)
        tarjeta.pack(fill="both", expand=True)

        fila_dif = ttk.Frame(tarjeta, style=f"{pref}.Card.TFrame")
        fila_dif.pack(fill="x", pady=(0, 8))

        ttk.Label(
            fila_dif,
            text="Dificultad:",
            style=f"{pref}.CardTitle.TLabel",
        ).pack(side="left", padx=(0, 10))

        for clave_dif, etiqueta_dif in [
            ("facil", "Fácil (10)"),
            ("media", "Normal (20)"),
            ("dificil", "Difícil (30)"),
        ]:
            ttk.Radiobutton(
                fila_dif,
                text=etiqueta_dif,
                variable=self.dificultad_juego_var,
                value=clave_dif,
                style=f"{pref}.TRadiobutton",
                command=lambda: self._cargar_pregunta_minijuego(reiniciar_puntaje=True),
            ).pack(side="left", padx=(0, 14))

        self.lbl_info_dificultad = ttk.Label(
            tarjeta,
            text="",
            style=f"{pref}.HeroSub.TLabel",
        )
        self.lbl_info_dificultad.pack(anchor="w", pady=(0, 8))

        self.lbl_progreso_juego = ttk.Label(
            tarjeta,
            text="",
            style=f"{pref}.CardTitle.TLabel",
        )
        self.lbl_progreso_juego.pack(anchor="w", pady=(0, 4))

        self.lbl_pregunta_juego = ttk.Label(
            tarjeta,
            text="",
            style=f"{pref}.Text.TLabel",
            font=("Segoe UI", 11, "bold"),
            wraplength=1020,
        )
        self.lbl_pregunta_juego.pack(anchor="w", pady=(0, 10))

        self.frame_opciones_juego = ttk.Frame(tarjeta, style=f"{pref}.Card.TFrame")
        self.frame_opciones_juego.pack(fill="x", pady=(0, 12))
        self.radios_juego: list[ttk.Radiobutton] = []

        for idx_op in range(3):
            rb = ttk.Radiobutton(
                self.frame_opciones_juego,
                text="",
                variable=self.opcion_elegida_juego,
                value=idx_op,
                style=f"{pref}.TRadiobutton",
            )
            rb.pack(anchor="w", padx=(12, 0), pady=3)
            self.radios_juego.append(rb)

        fila_botones = ttk.Frame(tarjeta, style=f"{pref}.Card.TFrame")
        fila_botones.pack(fill="x", pady=(4, 10))

        self.btn_comprobar_juego = ttk.Button(
            fila_botones,
            text="Comprobar respuesta",
            style=f"{pref}.Btn.TButton",
            command=self._comprobar_respuesta_juego,
        )
        self.btn_comprobar_juego.pack(side="left", padx=(0, 8))

        self.btn_siguiente_juego = ttk.Button(
            fila_botones,
            text="Siguiente pregunta",
            style=f"{pref}.Btn.TButton",
            command=self._siguiente_pregunta_juego,
        )
        self.btn_siguiente_juego.pack(side="left", padx=(0, 8))

        ttk.Button(
            fila_botones,
            text="Reiniciar ronda",
            style=f"{pref}.Btn.TButton",
            command=lambda: self._cargar_pregunta_minijuego(reiniciar_puntaje=True),
        ).pack(side="left", padx=(0, 8))

        self.btn_compartir_lumi = ttk.Button(
            fila_botones,
            text="Comentar resultado con Lumi",
            style=f"{pref}.Btn.TButton",
            command=self._compartir_juego_con_lumi,
        )
        self.btn_compartir_lumi.pack(side="right")

        self.texto_retro_juego = scrolledtext.ScrolledText(
            tarjeta,
            wrap=tk.WORD,
            height=6,
            font=("Segoe UI", 10),
            bg=tema["suave"],
            fg=tema["texto"],
            relief="solid",
            borderwidth=1,
            padx=12,
            pady=10,
            state="disabled",
        )
        self.texto_retro_juego.pack(fill="both", expand=True)

    def _cargar_pregunta_minijuego(self, reiniciar_puntaje: bool = False) -> None:
        if reiniciar_puntaje:
            self.indice_pregunta_juego = 0
            self.puntaje_juego = 0

        dif = self.dificultad_juego_var.get()
        datos_dif = MINIJUEGOS_EMOCIONES[dif]
        preguntas = datos_dif["preguntas"]
        total = len(preguntas)

        self.lbl_info_dificultad.configure(
            text=f"{datos_dif['icono']} {datos_dif['titulo']} — {datos_dif['descripcion']}"
        )

        self.respondida_actual = False
        self.opcion_elegida_juego.set(0)
        self.btn_comprobar_juego.configure(state="normal")

        if self.indice_pregunta_juego >= total:
            self.lbl_progreso_juego.configure(
                text=f"¡Ronda completada! Puntuación: {self.puntaje_juego}/{total}"
            )
            self.lbl_pregunta_juego.configure(
                text="Has completado todas las preguntas de este nivel de dificultad."
            )
            for rb in self.radios_juego:
                rb.configure(text="", state="disabled")
            self.btn_comprobar_juego.configure(state="disabled")
            self.btn_siguiente_juego.configure(state="disabled")
            self._escribir_retro_juego(
                f"Puntaje final en {datos_dif['titulo']}: {self.puntaje_juego} de {total} aciertos.\n"
                "Puedes pulsar 'Reiniciar ronda', elegir otra dificultad o 'Comentar resultado con Lumi'."
            )
            return

        actual = preguntas[self.indice_pregunta_juego]
        self.lbl_progreso_juego.configure(
            text=f"Pregunta {self.indice_pregunta_juego + 1} de {total}  |  Puntos: {self.puntaje_juego}"
        )
        self.lbl_pregunta_juego.configure(text=actual["pregunta"])

        for idx_op, rb in enumerate(self.radios_juego):
            if idx_op < len(actual["opciones"]):
                rb.configure(text=actual["opciones"][idx_op], state="normal")
            else:
                rb.configure(text="", state="disabled")

        self.btn_siguiente_juego.configure(state="disabled")
        self._escribir_retro_juego(
            "Elige una opción y haz clic en 'Comprobar respuesta' para ver la explicación."
        )

    def _comprobar_respuesta_juego(self) -> None:
        if self.respondida_actual:
            return

        dif = self.dificultad_juego_var.get()
        preguntas = MINIJUEGOS_EMOCIONES[dif]["preguntas"]
        if self.indice_pregunta_juego >= len(preguntas):
            return

        actual = preguntas[self.indice_pregunta_juego]
        elegida = self.opcion_elegida_juego.get()
        correcta = actual["correcta"]

        self.respondida_actual = True
        self.btn_comprobar_juego.configure(state="disabled")
        self.btn_siguiente_juego.configure(state="normal")

        if elegida == correcta:
            self.puntaje_juego += 1
            encabezado = "¡Respuesta acertada! (+1 punto)"
        else:
            texto_correcto = actual["opciones"][correcta]
            encabezado = f"No es esa esta vez. Opción acertada: '{texto_correcto}'"

        self.lbl_progreso_juego.configure(
            text=f"Pregunta {self.indice_pregunta_juego + 1} de {len(preguntas)}  |  Puntos: {self.puntaje_juego}"
        )
        self._escribir_retro_juego(f"{encabezado}\n\nExplicación: {actual['explicacion']}")

    def _siguiente_pregunta_juego(self) -> None:
        if not self.respondida_actual:
            self._escribir_retro_juego(
                "Primero pulsa 'Comprobar respuesta' para ver la retroalimentación de esta pregunta."
            )
            return
        self.indice_pregunta_juego += 1
        self._cargar_pregunta_minijuego(reiniciar_puntaje=False)

    def _escribir_retro_juego(self, texto: str) -> None:
        self.texto_retro_juego.configure(state="normal")
        self.texto_retro_juego.delete("1.0", tk.END)
        self.texto_retro_juego.insert(tk.END, texto)
        self.texto_retro_juego.configure(state="disabled")

    def _compartir_juego_con_lumi(self) -> None:
        dif = self.dificultad_juego_var.get()
        total = len(MINIJUEGOS_EMOCIONES[dif]["preguntas"])
        resumen = (
            f"Jugué al minijuego de emociones en dificultad '{dif}' "
            f"y obtuve {self.puntaje_juego}/{total} puntos."
        )
        self.notebook.select(self.pestana_lumi_id)
        self._agregar_mensaje_lumi("Tú", resumen, tag="usuario")

        if self.chat is None:
            self._agregar_mensaje_lumi(
                "Aviso",
                "Configura API_KEY_CODIGO o GEMINI_API_KEY en el código para que Lumi te responda.",
                tag="aviso",
            )
            return

        prompt = (
            f"{resumen} Como Lumi, dame un comentario cercano sobre mi práctica emocional "
            f"y una pregunta reflexiva o consejo breve relacionado con la dificultad {dif}."
        )
        self._enviar_prompt_a_lumi_async(prompt)

    def _construir_apartado_lumi(self, contenedor_tab: ttk.Frame) -> None:
        pref = "Lumi"
        tema = TEMA_LUMI
        area = self._crear_lienzo_con_contenido(
            contenedor_tab, tema, tema["patron"], tema["emojis_fondo"]
        )
        area.configure(padding=14)

        banner = ttk.Frame(area, style=f"{pref}.Card.TFrame", padding=(14, 10))
        banner.pack(fill="x", pady=(0, 12))
        ttk.Label(
            banner,
            text="✨ Lumi — Tu asistente de apoyo emocional",
            style=f"{pref}.HeroTitle.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            banner,
            text="Conversa con Lumi con calma: te escucha, valida tus emociones y te da ideas prácticas.",
            style=f"{pref}.HeroSub.TLabel",
        ).pack(anchor="w")

        tarjeta = ttk.Frame(area, style=f"{pref}.Card.TFrame", padding=14)
        tarjeta.pack(fill="both", expand=True)

        self.lumi_display = scrolledtext.ScrolledText(
            tarjeta,
            wrap=tk.WORD,
            font=("Segoe UI", 10),
            bg=tema["suave"],
            fg=tema["texto"],
            relief="solid",
            borderwidth=1,
            padx=14,
            pady=12,
            state="disabled",
        )
        self.lumi_display.pack(fill="both", expand=True, pady=(0, 10))
        self.lumi_display.tag_configure(
            "usuario", foreground="#284B47", font=("Segoe UI", 10, "bold")
        )
        self.lumi_display.tag_configure(
            "lumi", foreground=tema["acento"], font=("Segoe UI", 10, "bold")
        )
        self.lumi_display.tag_configure(
            "aviso", foreground=tema["texto_suave"], font=("Segoe UI", 9, "italic")
        )

        self._agregar_mensaje_lumi(
            "Lumi",
            "¡Hola! Soy Lumi. Estoy aquí para acompañarte sin juicios. Puedes contarme "
            "cómo te sientes hoy, hacer tu chequeo en cualquiera de las emociones o jugar en Minijuegos.",
            tag="lumi",
        )

        barra = ttk.Frame(tarjeta, style=f"{pref}.Card.TFrame")
        barra.pack(fill="x")

        self.entrada_lumi = tk.Entry(
            barra,
            font=("Segoe UI", 10),
            bg=tema["suave"],
            fg=tema["texto"],
            relief="solid",
            bd=1,
        )
        self.entrada_lumi.pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=4)
        self.entrada_lumi.bind("<Return>", lambda _e: self._enviar_a_lumi_usuario())

        self.btn_lumi = ttk.Button(
            barra,
            text="Hablar con Lumi",
            style=f"{pref}.Btn.TButton",
            command=self._enviar_a_lumi_usuario,
        )
        self.btn_lumi.pack(side="right")

    def _construir_apartado_historial(self, contenedor_tab: ttk.Frame) -> None:
        pref = "Hist"
        tema = TEMA_HISTORIAL
        area = self._crear_lienzo_con_contenido(
            contenedor_tab, tema, tema["patron"], tema["emojis_fondo"]
        )
        area.configure(padding=14)

        banner = ttk.Frame(area, style=f"{pref}.Card.TFrame", padding=(14, 10))
        banner.pack(fill="x", pady=(0, 12))
        ttk.Label(
            banner,
            text="📓 Historial emocional guardado",
            style=f"{pref}.HeroTitle.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            banner,
            text="Revisa tus chequeos anteriores, niveles detectados y notas.",
            style=f"{pref}.HeroSub.TLabel",
        ).pack(anchor="w")

        tarjeta = ttk.Frame(area, style=f"{pref}.Card.TFrame", padding=14)
        tarjeta.pack(fill="both", expand=True)

        barra_top = ttk.Frame(tarjeta, style=f"{pref}.Card.TFrame")
        barra_top.pack(fill="x", pady=(0, 8))
        ttk.Label(
            barra_top,
            text="Últimos registros:",
            style=f"{pref}.CardTitle.TLabel",
        ).pack(side="left")
        ttk.Button(
            barra_top,
            text="Actualizar",
            style=f"{pref}.Btn.TButton",
            command=self._refrescar_historial,
        ).pack(side="right")

        self.texto_historial = scrolledtext.ScrolledText(
            tarjeta,
            wrap=tk.WORD,
            font=("Segoe UI", 10),
            bg=tema["suave"],
            fg=tema["texto"],
            relief="solid",
            borderwidth=1,
            padx=14,
            pady=12,
            state="disabled",
        )
        self.texto_historial.pack(fill="both", expand=True)

    def _aplicar_ambiente_pestana(self, tab_id: str, emoji_override: str | None = None) -> None:
        tema = self.pestana_a_tema.get(tab_id, TEMA_HISTORIAL)
        clave_emo = self.pestana_a_clave.get(tab_id)

        if emoji_override:
            emoji_actual = emoji_override
        elif clave_emo:
            emoji_actual = CATALOGO_EMOCIONES[clave_emo]["icono"]
        else:
            emoji_actual = tema.get("icono", "🌿")

        self.root.configure(bg=tema["fondo"])
        self.top_bar.configure(bg=tema["suave"])
        self.top_bar_titulo_row.configure(bg=tema["suave"])
        self.lbl_emoji_estado.configure(text=emoji_actual, bg=tema["suave"])
        self.lbl_titulo_app.configure(bg=tema["suave"], fg=tema["texto"])
        self.lbl_sub_app.configure(bg=tema["suave"], fg=tema["texto_suave"])

        style = ttk.Style()
        style.configure("TNotebook", background=tema["fondo"])
        style.map(
            "TNotebook.Tab",
            background=[("selected", tema["tarjeta"])],
            foreground=[("selected", tema["acento"])],
        )

    def _conectar_lumi(self) -> None:
        if not self.api_key_configurada:
            self.client = None
            self.chat = None
            return

        try:
            self.client = genai.Client(api_key=self.api_key_configurada)
            self.chat = self.client.chats.create(
                model=MODELO,
                config=types.GenerateContentConfig(
                    system_instruction=INSTRUCCION_LUMI,
                    temperature=0.7,
                ),
            )
        except Exception as exc:
            self.client = None
            self.chat = None
            self._agregar_mensaje_lumi(
                "Aviso",
                f"No pude conectar a Lumi con la API Key configurada: {exc}",
                tag="aviso",
            )

    def _al_cambiar_pestana(self, _event=None) -> None:
        pestana_actual = self.notebook.select()
        self._aplicar_ambiente_pestana(pestana_actual)
        if pestana_actual == self.pestana_historial_id:
            self._refrescar_historial()

    def _escribir_area_resultado(self, clave: str, texto: str) -> None:
        area = self.resultados_texto[clave]
        area.configure(state="normal")
        area.delete("1.0", tk.END)
        area.insert(tk.END, texto)
        area.configure(state="disabled")

    def _evaluar_emocion(self, clave: str) -> None:
        datos = CATALOGO_EMOCIONES[clave]
        puntaje_total = 0
        respuestas_detalle: list[dict] = []

        for idx_p, (texto_pregunta, opciones) in enumerate(datos["preguntas"]):
            idx_op = self.vars_por_emocion[clave][idx_p].get()
            texto_elegido, puntos = opciones[idx_op]
            puntaje_total += puntos
            respuestas_detalle.append(
                {
                    "pregunta": texto_pregunta,
                    "respuesta": texto_elegido,
                    "puntos": puntos,
                }
            )

        nivel_data = calcular_nivel_desde_puntaje(clave, puntaje_total)
        etiqueta_nivel = nivel_data["etiqueta"]
        intensidad = nivel_data["intensidad"]
        mensajes_nivel = nivel_data["mensajes"]
        consejos_nivel = nivel_data["consejos"]
        nota = self.notas_por_emocion[clave].get().strip()

        if intensidad <= 4:
            emoji_nivel = datos["emojis_fondo"][0]
        elif intensidad <= 7:
            emoji_nivel = datos["emojis_fondo"][1]
        else:
            emoji_nivel = datos["emojis_fondo"][2]
        self._aplicar_ambiente_pestana(self.notebook.select(), emoji_override=emoji_nivel)

        entrada = guardar_emocion(
            datos["nombre"],
            etiqueta_nivel,
            intensidad,
            nota,
            respuestas_detalle,
        )
        self._refrescar_historial()

        lineas = [
            f"{datos['icono']} {datos['nombre'].upper()}",
            f"NIVEL DETECTADO: {etiqueta_nivel} ({intensidad}/10)  {emoji_nivel}",
            f"PUNTAJE DEL CHEQUEO: {puntaje_total}/15",
            "-" * 46,
            "\nMENSAJES PARA TI:",
        ]
        for msg in mensajes_nivel:
            lineas.append(f"  • {msg}")

        lineas.append("\nCONSEJOS PARA ESTE NIVEL:")
        for i, consejo in enumerate(consejos_nivel, start=1):
            lineas.append(f"  {i}. {consejo}")

        if nota:
            lineas.append(f"\nTU NOTA: {nota}")

        self._escribir_area_resultado(clave, "\n".join(lineas))

        resumen_usuario = (
            f"Chequeo de {datos['nombre']}: {etiqueta_nivel} ({intensidad}/10)"
            + (f" | Nota: {nota}" if nota else "")
        )
        self._agregar_mensaje_lumi("Tú", resumen_usuario, tag="usuario")

        if self.chat is None:
            self._agregar_mensaje_lumi(
                "Aviso",
                "Tu chequeo quedó guardado. Configura API_KEY_CODIGO o GEMINI_API_KEY "
                "en el código para que Lumi te responda aquí.",
                tag="aviso",
            )
            return

        detalles_str = "\n".join(
            f"- {r['pregunta']} -> {r['respuesta']}" for r in respuestas_detalle
        )
        consejos_str = "\n".join(f"- {c}" for c in consejos_nivel)
        prompt_lumi = (
            f"Acabo de completar mi chequeo emocional de 5 preguntas como {datos['nombre']}.\n"
            f"Nivel detectado: {etiqueta_nivel} (intensidad {intensidad}/10)\n"
            f"Respuestas:\n{detalles_str}\n"
            f"Consejos que ya vi en pantalla:\n{consejos_str}\n"
            + (f"Nota adicional: {entrada['nota']}\n" if entrada["nota"] else "")
            + "Como Lumi, acompáñame con empatía y dame ideas complementarias sin repetir exactamente lo mismo."
        )
        self._enviar_prompt_a_lumi_async(prompt_lumi)

    def _agregar_mensaje_lumi(self, remitente: str, texto: str, tag: str = "lumi") -> None:
        self.lumi_display.configure(state="normal")
        self.lumi_display.insert(tk.END, f"{remitente}: ", tag)
        self.lumi_display.insert(tk.END, f"{texto}\n\n")
        self.lumi_display.see(tk.END)
        self.lumi_display.configure(state="disabled")

    def _enviar_a_lumi_usuario(self) -> None:
        texto = self.entrada_lumi.get().strip()
        if not texto:
            return
        self.entrada_lumi.delete(0, tk.END)
        self._agregar_mensaje_lumi("Tú", texto, tag="usuario")

        if self.chat is None:
            self._agregar_mensaje_lumi(
                "Aviso",
                "Configura API_KEY_CODIGO o GEMINI_API_KEY en el código para chatear con Lumi.",
                tag="aviso",
            )
            return

        self._enviar_prompt_a_lumi_async(texto)

    def _enviar_prompt_a_lumi_async(self, prompt: str) -> None:
        self.btn_lumi.configure(state="disabled")
        self._agregar_mensaje_lumi("Aviso", "Lumi está pensando...", tag="aviso")

        def tarea() -> None:
            try:
                respuesta = self.chat.send_message(prompt)
                texto_resp = respuesta.text or "(Sin respuesta de texto)"
            except Exception as exc:
                texto_resp = f"Hubo un problema al hablar con Lumi: {exc}"

            self.root.after(0, lambda: self._mostrar_respuesta_lumi(texto_resp))

        threading.Thread(target=tarea, daemon=True).start()

    def _mostrar_respuesta_lumi(self, texto_resp: str) -> None:
        self._agregar_mensaje_lumi("Lumi", texto_resp, tag="lumi")
        self.btn_lumi.configure(state="normal")

    def _refrescar_historial(self) -> None:
        registros = cargar_registros()
        self.texto_historial.configure(state="normal")
        self.texto_historial.delete("1.0", tk.END)

        if not registros:
            self.texto_historial.insert(tk.END, "Aún no tienes emociones guardadas.")
        else:
            for item in reversed(registros[-25:]):
                clave_item = item.get("emocion", "").lower()
                icono_item = CATALOGO_EMOCIONES.get(clave_item, {}).get("icono", "🌿")
                self.texto_historial.insert(
                    tk.END,
                    f"{icono_item} [{item['fecha_hora']}] {item['emocion'].capitalize()} — "
                    f"{item.get('nivel', 'Sin nivel')} ({item['intensidad']}/10)\n",
                )
                if item.get("nota"):
                    self.texto_historial.insert(tk.END, f"   Nota: {item['nota']}\n")
                for r in item.get("cuestionario", []):
                    self.texto_historial.insert(
                        tk.END, f"   • {r['pregunta']} -> {r['respuesta']}\n"
                    )
                self.texto_historial.insert(tk.END, "\n" + "-" * 60 + "\n\n")

        self.texto_historial.configure(state="disabled")


def main() -> None:
    root = tk.Tk()
    AppEmocionesDesktop(root)
    root.mainloop()


if __name__ == "__main__":
    main()