#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de Ilustraciones, Tarjetas Visuales a Medida y Ganchos Gráficos para Reels Studio 2.0.
Todo se genera dinámicamente a partir del contenido real del video o de los textos/diseños
definidos por el usuario, sin textos predeterminados ni ejemplos fijos.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent
FONTS_DIR = ROOT / "fonts"
ILLUST_DIR = ROOT / "illustrations"
CUSTOM_ILLUST_DIR = ILLUST_DIR / "custom"
BRAND_ILLUST_DIR = ILLUST_DIR / "brand"

STARGETY_BRAND_ASSETS = {
    "stargety_iso_white": {
        "name": "Stargety Isotipo (Blanco)",
        "file": "isotipo-blanco2.png",
        "color": "#B2DD4C",
        "keywords": ["stargety", "marca", "isotipo"],
    },
    "stargety_iso_dark": {
        "name": "Stargety Isotipo (Oscuro)",
        "file": "isotipo-negro.png",
        "color": "#0B1120",
        "keywords": ["stargety"],
    },
    "stargety_logo_light": {
        "name": "Stargety Logo (Blanco)",
        "file": "logo-light.png",
        "color": "#B2DD4C",
        "keywords": ["stargety", "logo"],
    },
    "stargety_logo_dark": {
        "name": "Stargety Logo (Oscuro)",
        "file": "logo-dark.png",
        "color": "#0B1120",
        "keywords": ["stargety", "logo"],
    },
}

RSVG = shutil.which("rsvg-convert") or ""

STOPWORDS_ES = {
    "de", "la", "que", "el", "en", "y", "a", "los", "se", "del", "las", "un",
    "por", "con", "no", "una", "su", "para", "es", "al", "como", "más", "mas",
    "pero", "sus", "le", "ya", "o", "fue", "este", "ha", "sí", "si", "porque",
    "esta", "son", "entre", "está", "esta", "cuando", "muy", "sin", "sobre",
    "también", "tambien", "me", "hasta", "hay", "donde", "quien", "desde",
    "todo", "nos", "durante", "todos", "uno", "les", "ni", "contra", "otros",
    "ese", "eso", "ante", "ellos", "e", "esto", "mí", "mi", "antes", "algunos",
    "qué", "que", "unos", "yo", "otro", "otras", "otra", "él", "el", "tanto",
    "esa", "estos", "mucho", "quienes", "nada", "muchos", "cual", "poco",
    "ella", "estar", "estas", "algunas", "algo", "nosotros", "tú", "tu", "te",
    "ti", "tus", "mis", "ese", "esa", "esos", "esas", "aquí", "aqui", "ahí",
    "ahi", "allí", "alli", "así", "asi", "cada", "casi", "como", "cómo",
    "cuando", "cuándo", "donde", "dónde", "entonces", "era", "eran", "eres",
    "esa", "ese", "eso", "esta", "estaba", "estaban", "estado", "estamos",
    "están", "estan", "estar", "estas", "este", "esto", "estos", "estoy",
    "fue", "fueron", "fui", "fuimos", "ha", "había", "habia", "habían",
    "habian", "haber", "habrá", "habra", "hace", "hacen", "hacer", "hacia",
    "hago", "han", "has", "hay", "he", "hecho", "hemos", "hizo", "la", "las",
    "le", "les", "lo", "los", "me", "mi", "mis", "mía", "mia", "mías", "mias",
    "mío", "mio", "míos", "mios", "muy", "nada", "ni", "no", "nos", "nosotras",
    "nosotros", "nuestra", "nuestras", "nuestro", "nuestros", "o", "os", "otra",
    "otras", "otro", "otros", "para", "pero", "poco", "por", "porque", "que",
    "qué", "quien", "quién", "quienes", "quiénes", "se", "sea", "sean",
    "según", "segun", "ser", "será", "sera", "serán", "seran", "si", "sí",
    "sido", "siendo", "sin", "sino", "sois", "solamente", "solo", "sólo",
    "somos", "son", "soy", "su", "sus", "suya", "suyas", "suyo", "suyos",
    "tal", "también", "tambien", "tampoco", "tan", "tanto", "te", "tendrá",
    "tendra", "tendrán", "tendran", "tenemos", "tener", "tenga", "tengo",
    "tenía", "tenia", "tenido", "ti", "tiene", "tienen", "toda", "todas",
    "todo", "todos", "tu", "tú", "tus", "tuya", "tuyas", "tuyo", "tuyos",
    "un", "una", "unas", "uno", "unos", "usted", "ustedes", "va", "ir",
    "vamos", "van", "vaya", "verdad", "vez", "veces", "voy", "y", "ya", "yo"
}

# ---------------------------------------------------------------------------
# Catálogo de 16 Ilustraciones Vectoriales SVG + Palabras Clave (ES / EN)
# ---------------------------------------------------------------------------

ILLUSTRATION_CATALOG: Dict[str, dict] = {
    "ai": {
        "name": "Inteligencia Artificial",
        "color": "#E06350",
        "bg": "#FFF3EE",
        "keywords": [
            "ia", "ai", "claude", "gpt", "chatgpt", "gemini", "inteligencia",
            "agente", "agentes", "modelo", "modelos", "prompt", "prompts", "bot",
            "automatizar", "automatizacion", "automatico", "neuronal", "llm", "artificial"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <path d="M32 12L35.5 25.5L49 22L38 30.5L49 39L35.5 35.5L32 49L28.5 35.5L15 39L26 30.5L15 22L28.5 25.5L32 12Z" fill="#FFF8F4" stroke="#FFF8F4" stroke-width="2" stroke-linejoin="round"/>
          <circle cx="48" cy="16" r="3" fill="#FFE600"/>
          <circle cx="16" cy="48" r="2.5" fill="#FFE600"/>
        </svg>"""
    },
    "code": {
        "name": "Código y Tecnología",
        "color": "#7C5CFF",
        "bg": "#F3F0FF",
        "keywords": [
            "codigo", "código", "programar", "programacion", "programación", "dev", "software",
            "script", "web", "app", "python", "react", "html", "css", "js", "servidor",
            "github", "skill", "skills", "plugin", "plugins", "api", "terminal", "tech", "tecnologia", "tecnología"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <path d="M24 22L14 32L24 42" stroke="white" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M40 22L50 32L40 42" stroke="white" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M35 18L29 46" stroke="#22D3EE" stroke-width="4" stroke-linecap="round"/>
        </svg>"""
    },
    "video": {
        "name": "Video y Multimedia",
        "color": "#EC4899",
        "bg": "#FDF2F8",
        "keywords": [
            "video", "videos", "vídeo", "vídeos", "reel", "reels", "tiktok", "short", "shorts",
            "editar", "edicion", "edición", "camara", "cámara", "grabar", "pelicula", "película",
            "remotion", "hyperframes", "frame", "frames", "mp4", "clip", "pantalla", "canal", "youtube"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <rect x="12" y="16" width="40" height="32" rx="6" fill="white" fill-opacity="0.2" stroke="white" stroke-width="3.5"/>
          <path d="M27 25L40 32L27 39V25Z" fill="white"/>
          <line x1="12" y1="23" x2="52" y2="23" stroke="white" stroke-width="2.5"/>
        </svg>"""
    },
    "captions": {
        "name": "Voz y Comunicación",
        "color": "#06B6D4",
        "bg": "#ECFEFF",
        "keywords": [
            "subtitulo", "subtitulos", "subtítulo", "subtítulos", "captions",
            "caption", "texto", "voz", "audio", "hablar", "microfono", "micrófono", "mensaje",
            "whisper", "transcribir", "transcripcion", "palabra", "palabras", "idioma", "decir", "contar"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <rect x="11" y="15" width="42" height="30" rx="7" fill="white"/>
          <path d="M22 45L18 53L29 45H22Z" fill="white"/>
          <rect x="18" y="23" width="16" height="5" rx="2.5" fill="{color}"/>
          <rect x="37" y="23" width="9" height="5" rx="2.5" fill="#F59E0B"/>
          <rect x="18" y="32" width="28" height="5" rx="2.5" fill="#94A3B8"/>
        </svg>"""
    },
    "fire": {
        "name": "Impacto y Tendencia",
        "color": "#F97316",
        "bg": "#FFF7ED",
        "keywords": [
            "viral", "virales", "brutal", "increible", "increíble", "fuego",
            "tendencia", "boom", "secreto", "truco", "hack", "potente", "impacto",
            "locura", "mejor", "mejores", "fuerte", "energia", "energía", "poder"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <path d="M33 11C33 11 47 21 47 36C47 44.8 40.3 52 32 52C23.7 52 17 44.8 17 36C17 29 21.5 23 24 20C24 25 27 27 27 27C25 19 33 11 33 11Z" fill="#FFF7ED"/>
          <path d="M32 30C32 30 39 35 39 41.5C39 45.6 35.9 49 32 49C28.1 49 25 45.6 25 41.5C25 37.5 28.5 34 32 30Z" fill="#FACC15"/>
        </svg>"""
    },
    "idea": {
        "name": "Idea y Consejo",
        "color": "#EAB308",
        "bg": "#FEFCE8",
        "keywords": [
            "idea", "ideas", "consejo", "consejos", "tip", "tips", "aprender", "entiende",
            "clave", "importante", "saber", "piensa", "ejemplo", "explico", "mira", "luz", "creativo"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <path d="M32 13C23.7 13 17 19.7 17 28C17 33.3 19.8 38 24 40.6V45C24 46.7 25.3 48 27 48H37C38.7 48 40 46.7 40 45V40.6C44.2 38 47 33.3 47 28C47 19.7 40.3 13 32 13Z" fill="white"/>
          <rect x="26" y="51" width="12" height="4" rx="2" fill="white"/>
          <path d="M28 29L31 32L37 25" stroke="{color}" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>"""
    },
    "rocket": {
        "name": "Crecimiento y Lanzamiento",
        "color": "#6366F1",
        "bg": "#EEF2FF",
        "keywords": [
            "rapido", "rápido", "crecer", "lanzar", "escalar", "nivel", "futuro", "meta",
            "velocidad", "empezar", "despegar", "10x", "alcance", "potenciar", "avance", "avanzar"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <path d="M32 12C39 18 43 27 43 37L32 44L21 37C21 27 25 18 32 12Z" fill="white"/>
          <circle cx="32" cy="27" r="4.5" fill="{color}"/>
          <path d="M21 33L14 40L21 42V33Z" fill="#F43F5E"/>
          <path d="M43 33L50 40L43 42V33Z" fill="#F43F5E"/>
          <path d="M28 45L32 54L36 45H28Z" fill="#FACC15"/>
        </svg>"""
    },
    "money": {
        "name": "Finanzas y Negocio",
        "color": "#10B981",
        "bg": "#ECFDF5",
        "keywords": [
            "dinero", "ventas", "vender", "clientes", "cliente", "negocio", "negocios",
            "ganar", "ingresos", "precio", "gratis", "pagar", "dolar", "dolares", "dólares",
            "euro", "euros", "monetizar", "rentable", "factura", "comprar", "inversion", "inversión", "valor"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <circle cx="32" cy="32" r="18" fill="white"/>
          <path d="M32 19V45M37 25.5C37 23 34.8 21.5 32 21.5C29.2 21.5 27 23 27 25.5C27 31 37 29.5 37 35.5C37 38.2 34.8 40 32 40C29.2 40 27 38.2 27 35.5" stroke="{color}" stroke-width="4" stroke-linecap="round"/>
        </svg>"""
    },
    "chart": {
        "name": "Métricas y Resultados",
        "color": "#3B82F6",
        "bg": "#EFF6FF",
        "keywords": [
            "resultados", "resultado", "datos", "metricas", "métricas", "numero", "números",
            "estadistica", "subir", "mejorar", "vistas", "seguidores", "crecimiento",
            "porcentaje", "doble", "triple", "analisis", "análisis", "rendimiento"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <rect x="14" y="34" width="8" height="16" rx="3" fill="white" fill-opacity="0.7"/>
          <rect x="28" y="25" width="8" height="25" rx="3" fill="white" fill-opacity="0.85"/>
          <rect x="42" y="15" width="8" height="35" rx="3" fill="#FACC15"/>
          <path d="M15 28L29 19L45 12" stroke="white" stroke-width="3.5" stroke-linecap="round"/>
        </svg>"""
    },
    "time": {
        "name": "Tiempo y Productividad",
        "color": "#8B5CF6",
        "bg": "#F5F3FF",
        "keywords": [
            "tiempo", "horas", "hora", "minutos", "minuto", "segundos", "segundo",
            "ahorrar", "lento", "ahora", "hoy", "dia", "día", "semana", "esperar", "momento", "siempre"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <circle cx="32" cy="33" r="17" fill="white"/>
          <path d="M32 23V33L39 37" stroke="{color}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
          <rect x="26" y="11" width="12" height="4" rx="2" fill="#FACC15"/>
        </svg>"""
    },
    "check": {
        "name": "Éxito y Solución",
        "color": "#22C55E",
        "bg": "#F0FDF4",
        "keywords": [
            "listo", "facil", "fácil", "solucion", "solución", "perfecto", "gana", "logra",
            "funciona", "correcto", "lograr", "exito", "éxito", "paso", "bueno", "bien", "positivo"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <circle cx="32" cy="32" r="18" fill="white"/>
          <path d="M23 32.5L29 38.5L41.5 26" stroke="{color}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>"""
    },
    "warning": {
        "name": "Alerta y Atención",
        "color": "#EF4444",
        "bg": "#FEF2F2",
        "keywords": [
            "error", "errores", "cuidado", "nunca", "problema", "problemas", "difícil", "dificil",
            "fallo", "mal", "evita", "peligro", "atencion", "atención", "jamas", "jamás", "riesgo", "peor"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <path d="M32 13L51 47H13L32 13Z" fill="white" stroke="white" stroke-width="3" stroke-linejoin="round"/>
          <path d="M32 25V35" stroke="{color}" stroke-width="4.5" stroke-linecap="round"/>
          <circle cx="32" cy="41.5" r="2.5" fill="{color}"/>
        </svg>"""
    },
    "tools": {
        "name": "Herramientas y Proceso",
        "color": "#0EA5E9",
        "bg": "#F0F9FF",
        "keywords": [
            "herramienta", "herramientas", "sistema", "configurar", "ajustes", "crear", "construir",
            "flujo", "proceso", "metodo", "método", "usar", "uso", "media", "motor", "stack", "trabajo"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <circle cx="32" cy="32" r="11" stroke="white" stroke-width="5"/>
          <circle cx="32" cy="32" r="4" fill="#FACC15"/>
          <path d="M32 13V18M32 46V51M13 32H18M46 32H51M18.5 18.5L22 22M42 42L45.5 45.5M45.5 18.5L42 22M22 42L18.5 45.5" stroke="white" stroke-width="4.5" stroke-linecap="round"/>
        </svg>"""
    },
    "star": {
        "name": "Calidad y Destacado",
        "color": "#F59E0B",
        "bg": "#FFFBEB",
        "keywords": [
            "top", "estrella", "calidad", "profesional", "pro", "favorito", "especial",
            "unico", "único", "recomiendo", "oro", "premium", "excelente", "genial"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <path d="M32 13L37.6 24.4L50.2 26.2L41.1 35.1L43.2 47.6L32 41.7L20.8 47.6L22.9 35.1L13.8 26.2L26.4 24.4L32 13Z" fill="white" stroke="white" stroke-width="2" stroke-linejoin="round"/>
        </svg>"""
    },
    "brain": {
        "name": "Mente y Estrategia",
        "color": "#D946EF",
        "bg": "#FDF4FF",
        "keywords": [
            "mente", "cerebro", "memoria", "retencion", "retención", "psicologia", "psicología",
            "estrategia", "inteligente", "pensar", "entender", "conocimiento", "aprende", "historia"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <path d="M26 17C20.5 17 16 21.5 16 27C16 29.4 16.9 31.6 18.3 33.3C16.9 35 16 37.2 16 39.5C16 44.7 20.3 49 25.5 49H30V17H26Z" fill="white"/>
          <path d="M38 17C43.5 17 48 21.5 48 27C48 29.4 47.1 31.6 45.7 33.3C47.1 35 48 37.2 48 39.5C48 44.7 43.7 49 38.5 49H34V17H38Z" fill="white" fill-opacity="0.88"/>
        </svg>"""
    },
    "globe": {
        "name": "Mundo y Comunidad",
        "color": "#14B8A6",
        "bg": "#F0FDFA",
        "keywords": [
            "mundo", "global", "internet", "online", "sitio", "pagina", "página", "personas", "gente",
            "link", "enlace", "red", "redes", "comunidad", "publicar", "descargar", "vida", "lugar"
        ],
        "svg": """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect width="64" height="64" rx="16" fill="{color}"/>
          <circle cx="32" cy="32" r="18" stroke="white" stroke-width="3.8"/>
          <ellipse cx="32" cy="32" rx="9" ry="18" stroke="white" stroke-width="3.2"/>
          <line x1="14" y1="32" x2="50" y2="32" stroke="white" stroke-width="3.2"/>
        </svg>"""
    },
}

FALLBACK_KEYS = ["star", "idea", "fire", "rocket", "check", "tools", "captions", "video", "ai"]


def ensure_dirs():
    ILLUST_DIR.mkdir(parents=True, exist_ok=True)
    CUSTOM_ILLUST_DIR.mkdir(parents=True, exist_ok=True)
    BRAND_ILLUST_DIR.mkdir(parents=True, exist_ok=True)


def _hex_to_rgba(h: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    h = str(h or "#B2DD4C").strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return (178, 221, 76, alpha)
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)
    except Exception:
        return (178, 221, 76, alpha)


def load_font(name_or_file: str, size: int) -> ImageFont.FreeTypeFont:
    """
    Carga fuentes TrueType/OpenType con soporte completo de caracteres en español (ÁÉÍÓÚÑÜ¿¡).
    Prioriza Inter (tipografía oficial de Stargety) y Montserrat-Black.
    """
    candidates = [
        FONTS_DIR / name_or_file,
        FONTS_DIR / f"{name_or_file}.otf",
        FONTS_DIR / f"{name_or_file}.ttf",
        FONTS_DIR / "Inter-ExtraBold.otf",
        FONTS_DIR / "Inter-Black.otf",
        FONTS_DIR / "Inter-Bold.otf",
        FONTS_DIR / "Montserrat-Black.ttf",
        FONTS_DIR / "Montserrat-ExtraBold.ttf",
        FONTS_DIR / "Poppins-ExtraBold.ttf",
        FONTS_DIR / "LiberationSans-Bold.ttf",
        FONTS_DIR / "Anton-Regular.ttf",
    ]
    for c in candidates:
        if c.is_file():
            try:
                return ImageFont.truetype(str(c), size)
            except Exception:
                pass
    return ImageFont.load_default()


def render_svg_icon(key: str, size: int = 128, custom_color: Optional[str] = None) -> Image.Image:
    ensure_dirs()
    spec = ILLUSTRATION_CATALOG.get(key) or ILLUSTRATION_CATALOG["star"]
    color = custom_color or spec["color"]
    svg_code = spec["svg"].replace("{color}", color)

    cache_file = ILLUST_DIR / f"icon_{key}_{color.lstrip('#')}_{size}.png"
    if cache_file.is_file():
        try:
            return Image.open(cache_file).convert("RGBA")
        except Exception:
            pass

    if RSVG:
        try:
            proc = subprocess.run(
                [RSVG, "-w", str(size), "-h", str(size)],
                input=svg_code.encode("utf-8"),
                capture_output=True,
                timeout=10,
            )
            if proc.returncode == 0 and proc.stdout:
                cache_file.write_bytes(proc.stdout)
                return Image.open(cache_file).convert("RGBA")
        except Exception:
            pass

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, size - 1, size - 1], radius=size // 4, fill=_hex_to_rgba(color))
    return img


def get_catalog_list() -> List[dict]:
    ensure_dirs()
    out = []
    # Primero incluir los logos e isotipos oficiales de Stargety
    for bk, bv in STARGETY_BRAND_ASSETS.items():
        bp = BRAND_ILLUST_DIR / bv["file"]
        if bp.is_file():
            out.append({
                "id": bk,
                "name": bv["name"],
                "color": bv["color"],
                "keywords": bv["keywords"],
                "preview": str(bp),
                "brand": True,
            })
    for k, v in ILLUSTRATION_CATALOG.items():
        icon_path = ILLUST_DIR / f"preview_{k}.png"
        if not icon_path.is_file():
            img = render_svg_icon(k, 96)
            img.save(icon_path)
        out.append({
            "id": k,
            "name": v["name"],
            "color": v["color"],
            "keywords": v["keywords"][:6],
            "preview": str(icon_path),
        })
    for p in sorted(CUSTOM_ILLUST_DIR.glob("*")):
        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
            out.append({
                "id": f"custom:{p.name}",
                "name": p.stem,
                "color": "#B2DD4C",
                "keywords": [p.stem.lower()],
                "preview": str(p),
                "custom": True,
            })
    return out


def load_illustration_image(icon_key: str, size: int, accent_hex: Optional[str] = None) -> Optional[Image.Image]:
    if not icon_key or str(icon_key).lower() == "none":
        return None
    if icon_key in STARGETY_BRAND_ASSETS:
        bp = BRAND_ILLUST_DIR / STARGETY_BRAND_ASSETS[icon_key]["file"]
        if bp.is_file():
            try:
                im = Image.open(bp).convert("RGBA")
                im.thumbnail((size, size), Image.Resampling.LANCZOS)
                canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                canvas.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
                return canvas
            except Exception:
                pass
    if str(icon_key).startswith("custom:"):
        fname = str(icon_key).split(":", 1)[1]
        p = CUSTOM_ILLUST_DIR / fname
        if p.is_file():
            try:
                im = Image.open(p).convert("RGBA")
                im.thumbnail((size, size), Image.Resampling.LANCZOS)
                canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                canvas.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
                return canvas
            except Exception:
                pass
    return render_svg_icon(icon_key, size, accent_hex)


# ---------------------------------------------------------------------------
# Análisis de Transcripción a Medida (Extracción de Frases Clave y Ganchos Reales)
# ---------------------------------------------------------------------------

def _normalize_word(w: str) -> str:
    w = w.lower().strip()
    w = re.sub(r"[^\wáéíóúñü]", "", w)
    return w


def detect_icon_for_text(text: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Devuelve (icon_key, matched_phrase) según las palabras reales del texto.
    """
    raw_words = [w.strip(".,;:!?¿¡\"'()[]") for w in (text or "").split()]
    for w in raw_words:
        nw = _normalize_word(w)
        if len(nw) < 2:
            continue
        for k, spec in ILLUSTRATION_CATALOG.items():
            if nw in spec["keywords"]:
                return k, w
    return None, None


def summarize_cue_phrase(text: str, max_words: int = 4) -> str:
    """
    Extrae una frase corta y con sentido a partir de una línea real dicha en el video,
    conservando acentos y caracteres en español.
    """
    clean = re.sub(r"<[^>]+>", "", text or "").strip()
    clean = re.sub(r"\s+", " ", clean)
    if not clean:
        return ""
    tokens = [w.strip(".,;:!?¿¡\"'()[]") for w in clean.split()]
    tokens = [t for t in tokens if t]
    if len(tokens) <= max_words:
        return " ".join(tokens)

    # Buscar ventana de palabras con mayor peso semántico (no stopwords)
    best_score = -1
    best_slice = tokens[:max_words]
    for i in range(0, len(tokens) - max_words + 1):
        window = tokens[i:i + max_words]
        # Evitar empezar o terminar en preposición/conjunción débil si es posible
        first_norm = _normalize_word(window[0])
        last_norm = _normalize_word(window[-1])
        score = sum(len(w) + (6 if _normalize_word(w) not in STOPWORDS_ES else -2) for w in window)
        if first_norm in STOPWORDS_ES:
            score -= 3
        if last_norm in STOPWORDS_ES:
            score -= 4
        if score > best_score:
            best_score = score
            best_slice = window
    return " ".join(best_slice)


def extract_custom_content_from_cues(cues: List[dict], duration: float = 0.0) -> dict:
    """
    Analiza las líneas reales del SRT de un video y construye a medida:
    - 'hooks': hasta 3 propuestas de gancho extraídas de las frases más impactantes del propio video
    - 'cards': lista de tarjetas hechas a medida [{'icon', 'title', 'badge', 'start', 'end'}]
    """
    if not cues:
        return {"hooks": [], "cards": []}

    hooks = []
    # Primer gancho: frase inicial real del hablante resumida
    first_phrase = summarize_cue_phrase(cues[0].get("text", ""), max_words=5)
    if first_phrase:
        hooks.append(first_phrase.upper())

    # Buscar otras frases con palabras clave o alta densidad en el resto del video
    scored_cues = []
    for idx, c in enumerate(cues):
        txt = re.sub(r"<[^>]+>", "", c.get("text") or "").strip()
        if not txt or len(txt) < 4:
            continue
        ik, matched = detect_icon_for_text(txt)
        phrase = summarize_cue_phrase(txt, max_words=4)
        words_meaningful = [w for w in phrase.split() if _normalize_word(w) not in STOPWORDS_ES]
        score = len("".join(words_meaningful)) + (15 if ik else 0)
        scored_cues.append({
            "idx": idx,
            "score": score,
            "icon": ik or FALLBACK_KEYS[idx % len(FALLBACK_KEYS)],
            "has_keyword": bool(ik),
            "matched": matched,
            "phrase": phrase,
            "full_text": txt,
            "start": round(float(c.get("start", 0.0)), 2),
            "end": round(float(c.get("end", 0.0)), 2),
        })

    # Añadir 2 opciones más de gancho basadas en las frases con mayor puntuación del video
    for sc in sorted(scored_cues, key=lambda x: x["score"], reverse=True):
        cand = sc["phrase"].upper()
        if cand and cand not in hooks:
            hooks.append(cand)
        if len(hooks) >= 3:
            break

    # Seleccionar tarjetas bien espaciadas en el tiempo a lo largo del video
    selected_cards = []
    last_t = -3.0
    min_gap = max(2.2, (duration / 6.0) if duration > 0 else 2.8)
    for sc in scored_cues:
        if sc["start"] - last_t < min_gap and len(selected_cards) > 0:
            continue
        if not sc["phrase"]:
            continue
        selected_cards.append({
            "icon": sc["icon"],
            "title": sc["phrase"],
            "badge": "",
            "start": sc["start"],
            "end": round(min(duration if duration > 0 else sc["end"] + 2.0, max(sc["end"], sc["start"] + 2.0)), 2),
        })
        last_t = sc["start"]
        if len(selected_cards) >= 6:
            break

    return {
        "hooks": hooks,
        "cards": selected_cards,
    }


# ---------------------------------------------------------------------------
# Renderizadores Gráficos a Medida (Tarjetas, Ilustraciones y Ganchos)
# ---------------------------------------------------------------------------

def render_claude_card(
    index_num: int,
    title: str,
    icon_key: str = "star",
    badge_text: str = "",
    accent_hex: str = "#E06350",
    width: int = 860,
    height: int = 118,
    out_path: Optional[Path] = None,
) -> Path:
    """
    Renderiza una tarjeta editorial numerada hecha a medida.
    - Soporta todos los caracteres en español (usando Montserrat-Black / ExtraBold).
    - El badge derecho es 100% opcional: si `badge_text` está vacío, el título aprovecha todo el ancho.
    """
    pad = 18
    canvas_w = width + pad * 2
    canvas_h = height + pad * 2

    base = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle(
        [pad, pad + 6, pad + width, pad + height + 6],
        radius=height // 2,
        fill=(15, 12, 10, 95),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))
    base.alpha_composite(shadow)

    d = ImageDraw.Draw(base)
    accent = _hex_to_rgba(accent_hex, 255)
    accent_soft = _hex_to_rgba(accent_hex, 42)
    border_col = _hex_to_rgba(accent_hex, 150)

    x0, y0, x1, y1 = pad, pad, pad + width, pad + height
    d.rounded_rectangle([x0, y0, x1, y1], radius=height // 2, fill=(253, 248, 245, 248), outline=border_col, width=3)

    circle_r = (height - 26) // 2
    cx = x0 + 16 + circle_r
    cy = y0 + height // 2
    d.ellipse([cx - circle_r, cy - circle_r, cx + circle_r, cy + circle_r], fill=accent)

    num_str = f"{index_num:02d}"
    f_num = load_font("Montserrat-Black.ttf", int(circle_r * 0.92))
    nb = d.textbbox((0, 0), num_str, font=f_num)
    nw, nh = nb[2] - nb[0], nb[3] - nb[1]
    d.text((cx - nw / 2, cy - nh / 2 - nb[1]), num_str, font=f_num, fill=(255, 255, 255, 255))

    ix = int(cx + circle_r + 14)
    icon_sz = int(circle_r * 1.32)
    icon_img = load_illustration_image(icon_key, icon_sz, accent_hex)
    if icon_img is not None:
        iy = int(cy - icon_sz // 2)
        base.alpha_composite(icon_img, (ix, iy))
        tx = ix + icon_sz + 16
    else:
        tx = ix + 4

    btext = str(badge_text or "").strip()
    if btext:
        f_badge = load_font("Montserrat-ExtraBold.ttf", 21)
        bb = d.textbbox((0, 0), btext, font=f_badge)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        pill_w = max(116, bw + 36)
        pill_h = height - 36
        px1 = x1 - 18
        px0 = px1 - pill_w
        py0 = cy - pill_h // 2
        py1 = cy + pill_h // 2
        d.rounded_rectangle([px0, py0, px1, py1], radius=pill_h // 2, fill=accent_soft)
        d.text((px0 + (pill_w - bw) / 2, cy - bh / 2 - bb[1]), btext, font=f_badge, fill=accent)
        max_tw = px0 - tx - 16
    else:
        max_tw = x1 - tx - 26

    clean_title = (title or "").strip()
    font_size = 34
    f_title = load_font("Montserrat-Black.ttf", font_size)
    tb = d.textbbox((0, 0), clean_title, font=f_title)
    while (tb[2] - tb[0]) > max_tw and font_size > 19:
        font_size -= 2
        f_title = load_font("Montserrat-Black.ttf", font_size)
        tb = d.textbbox((0, 0), clean_title, font=f_title)
    th = tb[3] - tb[1]
    d.text((tx, cy - th / 2 - tb[1]), clean_title, font=f_title, fill=(22, 20, 19, 255))

    if out_path is None:
        out_path = ILLUST_DIR / f"temp_claude_{index_num}.png"
    base.save(out_path)
    return out_path


def render_badge_pop(
    title: str,
    icon_key: str = "star",
    accent_hex: str = "#FFE600",
    style_mode: str = "badge_pop",
    badge_tag: str = "",
    out_path: Optional[Path] = None,
) -> Path:
    """
    Renderiza una ilustración o tarjeta contextual a medida:
    - 'icon_float': Ilustración vectorial limpia con sombra/glow sin texto forzado.
    - 'badge_pop': Tarjeta oscura/glass con icono + el texto real del video o del usuario.
    """
    spec = ILLUSTRATION_CATALOG.get(icon_key) or ILLUSTRATION_CATALOG["star"]
    color_hex = spec["color"] if icon_key in ILLUSTRATION_CATALOG else accent_hex

    if style_mode == "png_clean":
        sz = 340
        if str(icon_key).startswith("custom:"):
            fname = str(icon_key).split(":", 1)[1]
            p = CUSTOM_ILLUST_DIR / fname
            if p.is_file():
                try:
                    raw_im = Image.open(p).convert("RGBA")
                    raw_im.thumbnail((sz, sz), Image.Resampling.LANCZOS)
                    canvas = Image.new("RGBA", (raw_im.width + 24, raw_im.height + 24), (0, 0, 0, 0))
                    canvas.alpha_composite(raw_im, (12, 12))
                    if out_path is None:
                        out_path = ILLUST_DIR / "temp_png_clean.png"
                    canvas.save(out_path)
                    return out_path
                except Exception:
                    pass
        icon_im = load_illustration_image(icon_key, 260, accent_hex)
        canvas = Image.new("RGBA", (284, 284), (0, 0, 0, 0))
        if icon_im is not None:
            canvas.alpha_composite(icon_im, (12, 12))
        if out_path is None:
            out_path = ILLUST_DIR / "temp_png_clean.png"
        canvas.save(out_path)
        return out_path

    if style_mode == "icon_float" or not (title or "").strip():
        sz = 220
        canvas = Image.new("RGBA", (sz + 40, sz + 40), (0, 0, 0, 0))
        glow = Image.new("RGBA", (sz + 40, sz + 40), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([20, 24, sz + 20, sz + 24], fill=_hex_to_rgba(color_hex, 115))
        glow = glow.filter(ImageFilter.GaussianBlur(14))
        canvas.alpha_composite(glow)

        d = ImageDraw.Draw(canvas)
        d.rounded_rectangle([24, 24, sz + 16, sz + 16], radius=48, fill=(255, 255, 255, 245))
        icon_im = load_illustration_image(icon_key, sz - 24)
        if icon_im is not None:
            canvas.alpha_composite(icon_im, (32, 32))
        if out_path is None:
            out_path = ILLUST_DIR / "temp_float.png"
        canvas.save(out_path)
        return out_path

    clean_title = (title or "").strip()[:32]
    tag_text = (badge_tag or "").strip()[:24]

    f_title = load_font("Montserrat-Black.ttf", 34)
    f_sub = load_font("Montserrat-ExtraBold.ttf", 18)

    dummy = Image.new("RGBA", (10, 10))
    dd = ImageDraw.Draw(dummy)
    tb = dd.textbbox((0, 0), clean_title, font=f_title)
    tw = tb[2] - tb[0]
    th = tb[3] - tb[1]

    sub_w = 0
    if tag_text:
        sb = dd.textbbox((0, 0), tag_text, font=f_sub)
        sub_w = sb[2] - sb[0]

    icon_sz = 104
    icon_im = load_illustration_image(icon_key, icon_sz)
    has_icon = icon_im is not None

    text_block_w = max(tw, sub_w)
    card_w = max(340, min(880, (icon_sz + 24 if has_icon else 0) + text_block_w + 68))
    card_h = 136
    pad = 20

    canvas = Image.new("RGBA", (card_w + pad * 2, card_h + pad * 2), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (card_w + pad * 2, card_h + pad * 2), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([pad, pad + 8, pad + card_w, pad + card_h + 8], radius=34, fill=(0, 0, 0, 145))
    shadow = shadow.filter(ImageFilter.GaussianBlur(12))
    canvas.alpha_composite(shadow)

    d = ImageDraw.Draw(canvas)
    border_col = _hex_to_rgba(accent_hex, 215)
    d.rounded_rectangle(
        [pad, pad, pad + card_w, pad + card_h],
        radius=34,
        fill=(15, 18, 28, 240),
        outline=border_col,
        width=4,
    )

    if has_icon:
        ix = pad + 18
        iy = pad + (card_h - icon_sz) // 2
        canvas.alpha_composite(icon_im, (ix, iy))
        tx = ix + icon_sz + 20
    else:
        tx = pad + 28

    # Si no cabe en el ancho, ajustar fuente del título
    max_avail_w = (pad + card_w) - tx - 22
    f_size = 34
    while (tb[2] - tb[0]) > max_avail_w and f_size > 20:
        f_size -= 2
        f_title = load_font("Montserrat-Black.ttf", f_size)
        tb = d.textbbox((0, 0), clean_title, font=f_title)
        th = tb[3] - tb[1]

    cy = pad + card_h // 2
    if tag_text:
        d.text((tx, pad + 26), tag_text, font=f_sub, fill=_hex_to_rgba(accent_hex, 255))
        d.text((tx, pad + 54 - tb[1]), clean_title, font=f_title, fill=(255, 255, 255, 255))
    else:
        d.text((tx, cy - th / 2 - tb[1]), clean_title, font=f_title, fill=(255, 255, 255, 255))

    if out_path is None:
        out_path = ILLUST_DIR / "temp_badge.png"
    canvas.save(out_path)
    return out_path


def render_stargety_glass_card(
    index_num: int,
    title: str,
    icon_key: str = "star",
    badge_text: str = "",
    accent_hex: str = "#B2DD4C",
    width: int = 860,
    height: int = 118,
    out_path: Optional[Path] = None,
) -> Path:
    """
    Renderiza una tarjeta oficial del sistema de diseño Stargety — Glass Frost:
    - Fondo Deep Navy Glass (#0b1120 @ 92% opacidad) con borde esmerilado y brillo verde lima (#b2dd4c).
    - Círculo/Píldora izquierda en verde lima (#b2dd4c) con número en #0b1120 (Inter-ExtraBold).
    - Contenedor de icono estilo .glass-card .icon (rgba(178,221,76,0.14), radius 16px).
    - Tipografía Inter-ExtraBold en #eef3fa y badge opcional estilo .tagline-badge.
    """
    pad = 20
    canvas_w = width + pad * 2
    canvas_h = height + pad * 2

    base = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    # Sombra con glow verde lima sutil (según --shadow-glow de tokens.css)
    glow = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    accent = _hex_to_rgba(accent_hex, 255)
    gd.rounded_rectangle(
        [pad, pad + 6, pad + width, pad + height + 6],
        radius=28,
        fill=_hex_to_rgba(accent_hex, 68),
    )
    glow = glow.filter(ImageFilter.GaussianBlur(12))
    base.alpha_composite(glow)

    d = ImageDraw.Draw(base)
    x0, y0, x1, y1 = pad, pad, pad + width, pad + height
    # Superficie Glass Frost (#0b1120 + borde translúcido con acento)
    d.rounded_rectangle(
        [x0, y0, x1, y1],
        radius=28,
        fill=(11, 17, 32, 238),
        outline=_hex_to_rgba(accent_hex, 145),
        width=3,
    )
    # Brillo superior de cristal esmerilado
    d.rounded_rectangle(
        [x0 + 3, y0 + 3, x1 - 3, y0 + height // 2],
        radius=24,
        fill=(255, 255, 255, 11),
    )

    circle_r = (height - 30) // 2
    cx = x0 + 18 + circle_r
    cy = y0 + height // 2
    d.ellipse([cx - circle_r, cy - circle_r, cx + circle_r, cy + circle_r], fill=accent)

    num_str = f"{index_num:02d}"
    f_num = load_font("Inter-ExtraBold.otf", int(circle_r * 0.92))
    nb = d.textbbox((0, 0), num_str, font=f_num)
    nw, nh = nb[2] - nb[0], nb[3] - nb[1]
    d.text((cx - nw / 2, cy - nh / 2 - nb[1]), num_str, font=f_num, fill=(11, 17, 32, 255))

    ix = int(cx + circle_r + 14)
    icon_box_sz = int(circle_r * 1.65)
    icon_img = load_illustration_image(icon_key, int(icon_box_sz * 0.76), accent_hex)
    if icon_img is not None:
        bx0 = ix
        by0 = int(cy - icon_box_sz // 2)
        d.rounded_rectangle(
            [bx0, by0, bx0 + icon_box_sz, by0 + icon_box_sz],
            radius=16,
            fill=_hex_to_rgba(accent_hex, 34),
            outline=_hex_to_rgba(accent_hex, 75),
            width=1,
        )
        base.alpha_composite(
            icon_img,
            (bx0 + (icon_box_sz - icon_img.width) // 2, by0 + (icon_box_sz - icon_img.height) // 2),
        )
        tx = bx0 + icon_box_sz + 16
    else:
        tx = ix + 6

    btext = str(badge_text or "").strip().upper()
    if btext:
        f_badge = load_font("Inter-Bold.otf", 19)
        bb = d.textbbox((0, 0), btext, font=f_badge)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        pill_w = max(110, bw + 34)
        pill_h = height - 42
        px1 = x1 - 18
        px0 = px1 - pill_w
        py0 = cy - pill_h // 2
        py1 = cy + pill_h // 2
        # Tagline badge de tokens.css: rgba(178,221,76,0.12) + borde rgba(178,221,76,0.28)
        d.rounded_rectangle(
            [px0, py0, px1, py1],
            radius=pill_h // 2,
            fill=_hex_to_rgba(accent_hex, 32),
            outline=_hex_to_rgba(accent_hex, 90),
            width=2,
        )
        d.text((px0 + (pill_w - bw) / 2, cy - bh / 2 - bb[1]), btext, font=f_badge, fill=accent)
        max_tw = px0 - tx - 16
    else:
        max_tw = x1 - tx - 26

    clean_title = (title or "").strip()
    font_size = 33
    f_title = load_font("Inter-ExtraBold.otf", font_size)
    tb = d.textbbox((0, 0), clean_title, font=f_title)
    while (tb[2] - tb[0]) > max_tw and font_size > 19:
        font_size -= 2
        f_title = load_font("Inter-ExtraBold.otf", font_size)
        tb = d.textbbox((0, 0), clean_title, font=f_title)
    th = tb[3] - tb[1]
    d.text((tx, cy - th / 2 - tb[1]), clean_title, font=f_title, fill=(238, 243, 250, 255))

    if out_path is None:
        out_path = ILLUST_DIR / f"temp_stargety_{index_num}.png"
    base.save(out_path)
    return out_path


def render_growth_metric_card(
    title: str,
    value: str = "+145%",
    badge_text: str = "METRIC KPI",
    accent_hex: str = "#B2DD4C",
    width: int = 860,
    height: int = 145,
    out_path: Optional[Path] = None,
) -> Path:
    """
    Renderiza una tarjeta estilo Motion Graphics de Métrica / Crecimiento (Prompt-Motion):
    - Encabezado con badge y acento.
    - Valor numérico gigante con tipografía Inter-ExtraBold y color verde lima / acento.
    - Gráfico sparkline ascendente estilizado a la derecha.
    - Fondo Deep Navy Glass con borde translúcido.
    """
    pad = 20
    canvas_w = width + pad * 2
    canvas_h = height + pad * 2
    base = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.rounded_rectangle([pad, pad + 6, pad + width, pad + height + 6], radius=28, fill=_hex_to_rgba(accent_hex, 70))
    glow = glow.filter(ImageFilter.GaussianBlur(14))
    base.alpha_composite(glow)

    d = ImageDraw.Draw(base)
    x0, y0, x1, y1 = pad, pad, pad + width, pad + height
    d.rounded_rectangle([x0, y0, x1, y1], radius=28, fill=(11, 17, 32, 240), outline=_hex_to_rgba(accent_hex, 160), width=3)
    d.rounded_rectangle([x0 + 3, y0 + 3, x1 - 3, y0 + height // 2], radius=24, fill=(255, 255, 255, 10))

    # Badge superior
    badge = (badge_text or "CRECIMIENTO").upper()
    f_badge = load_font("Inter-ExtraBold.otf", 15)
    d.rounded_rectangle([x0 + 28, y0 + 16, x0 + 28 + len(badge) * 11 + 24, y0 + 42], radius=10, fill=_hex_to_rgba(accent_hex, 36), outline=_hex_to_rgba(accent_hex, 90), width=1)
    d.text((x0 + 40, y0 + 20), badge, font=f_badge, fill=_hex_to_rgba(accent_hex, 255))

    # Valor numérico gigante
    val_str = str(value or "+145%")
    f_val = load_font("Inter-ExtraBold.otf", 52)
    d.text((x0 + 28, y0 + 50), val_str, font=f_val, fill=_hex_to_rgba(accent_hex, 255))

    # Título explicativo a la derecha del valor
    val_bbox = d.textbbox((0, 0), val_str, font=f_val)
    val_w = val_bbox[2] - val_bbox[0]
    f_title = load_font("Inter-ExtraBold.otf", 24)
    tx = x0 + 44 + val_w
    d.text((tx, y0 + 64), (title or "Crecimiento del negocio")[:34], font=f_title, fill=(238, 243, 250, 255))

    # Mini gráfico ascendente (sparkline verde lima) en el cuadrante derecho
    chart_x0 = x1 - 150
    chart_y0 = y0 + height - 24
    points = [
        (chart_x0, chart_y0),
        (chart_x0 + 32, chart_y0 - 22),
        (chart_x0 + 64, chart_y0 - 14),
        (chart_x0 + 96, chart_y0 - 42),
        (chart_x0 + 128, chart_y0 - 64),
    ]
    for i in range(len(points) - 1):
        d.line([points[i], points[i+1]], fill=_hex_to_rgba(accent_hex, 230), width=4)
        d.ellipse([points[i+1][0] - 4, points[i+1][1] - 4, points[i+1][0] + 4, points[i+1][1] + 4], fill=_hex_to_rgba(accent_hex, 255))

    if out_path:
        base.save(out_path, format="PNG")
    return out_path or base


def render_terminal_card(
    title: str,
    command_text: str = "claude --prompt-motion",
    output_text: str = "✔ 100% completado · 0 errores",
    accent_hex: str = "#B2DD4C",
    width: int = 860,
    height: int = 145,
    out_path: Optional[Path] = None,
) -> Path:
    """
    Renderiza una tarjeta estilo Terminal / Code Box Motion (Prompt-Motion):
    - Barra de título con botones estilo macOS (rojo, amarillo, verde) y 'bash ~ /stargety'.
    - Línea de comando '$ command'.
    - Salida de ejecución con checkmark en verde lima / acento.
    """
    pad = 20
    canvas_w = width + pad * 2
    canvas_h = height + pad * 2
    base = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.rounded_rectangle([pad, pad + 6, pad + width, pad + height + 6], radius=24, fill=_hex_to_rgba(accent_hex, 50))
    glow = glow.filter(ImageFilter.GaussianBlur(12))
    base.alpha_composite(glow)

    d = ImageDraw.Draw(base)
    x0, y0, x1, y1 = pad, pad, pad + width, pad + height
    d.rounded_rectangle([x0, y0, x1, y1], radius=24, fill=(7, 11, 20, 248), outline=(30, 41, 59, 200), width=2)

    bar_h = 36
    d.rounded_rectangle([x0, y0, x1, y0 + bar_h], radius=24, fill=(15, 23, 42, 255))
    d.rectangle([x0, y0 + 16, x1, y0 + bar_h], fill=(15, 23, 42, 255))
    d.line([x0, y0 + bar_h, x1, y0 + bar_h], fill=(30, 41, 59, 200), width=1)

    d.ellipse([x0 + 18, y0 + 12, x0 + 28, y0 + 22], fill=(239, 68, 68, 240))
    d.ellipse([x0 + 34, y0 + 12, x0 + 44, y0 + 22], fill=(245, 158, 11, 240))
    d.ellipse([x0 + 50, y0 + 12, x0 + 60, y0 + 22], fill=(16, 185, 129, 240))

    f_bar = load_font("Inter-ExtraBold.otf", 13)
    d.text((x0 + 74, y0 + 10), "bash · ~/stargety-motion", font=f_bar, fill=(148, 163, 184, 255))

    f_code = load_font("Inter-ExtraBold.otf", 22)
    cmd = command_text or title or "claude --prompt-motion"
    d.text((x0 + 24, y0 + bar_h + 16), f"$ {cmd}", font=f_code, fill=(238, 243, 250, 255))

    out_msg = output_text or "✔ Proceso ejecutado con éxito"
    f_sub = load_font("Inter-ExtraBold.otf", 18)
    d.text((x0 + 24, y0 + bar_h + 52), f"➜ {out_msg}", font=f_sub, fill=_hex_to_rgba(accent_hex, 255))

    if out_path:
        base.save(out_path, format="PNG")
    return out_path or base


def render_browser_card(
    title: str,
    url_text: str = "stargety.com/reels",
    subtitle: str = "Plataforma de Creación Vertical",
    accent_hex: str = "#B2DD4C",
    width: int = 860,
    height: int = 145,
    out_path: Optional[Path] = None,
) -> Path:
    """
    Renderiza una tarjeta estilo Browser Window / UI Mockup (Prompt-Motion):
    - Barra de navegación con pastilla de URL y candado SSL.
    - Contenido limpio y tipografía editorial.
    """
    pad = 20
    canvas_w = width + pad * 2
    canvas_h = height + pad * 2
    base = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.rounded_rectangle([pad, pad + 6, pad + width, pad + height + 6], radius=26, fill=_hex_to_rgba(accent_hex, 55))
    glow = glow.filter(ImageFilter.GaussianBlur(12))
    base.alpha_composite(glow)

    d = ImageDraw.Draw(base)
    x0, y0, x1, y1 = pad, pad, pad + width, pad + height
    d.rounded_rectangle([x0, y0, x1, y1], radius=26, fill=(11, 17, 32, 245), outline=_hex_to_rgba(accent_hex, 130), width=2)

    bar_h = 36
    d.rounded_rectangle([x0, y0, x1, y0 + bar_h], radius=26, fill=(15, 23, 42, 255))
    d.rectangle([x0, y0 + 16, x1, y0 + bar_h], fill=(15, 23, 42, 255))
    d.line([x0, y0 + bar_h, x1, y0 + bar_h], fill=(51, 65, 85, 180), width=1)

    d.ellipse([x0 + 18, y0 + 13, x0 + 27, y0 + 22], fill=(239, 68, 68, 220))
    d.ellipse([x0 + 33, y0 + 13, x0 + 42, y0 + 22], fill=(245, 158, 11, 220))
    d.ellipse([x0 + 48, y0 + 13, x0 + 57, y0 + 22], fill=(16, 185, 129, 220))

    url_pill_w = 320
    ux0 = x0 + 74
    d.rounded_rectangle([ux0, y0 + 7, ux0 + url_pill_w, y0 + 29], radius=10, fill=(11, 17, 32, 220), outline=(51, 65, 85, 200), width=1)
    f_url = load_font("Inter-ExtraBold.otf", 12)
    d.text((ux0 + 12, y0 + 10), f"🔒 {url_text or 'prompt-motion.com'}", font=f_url, fill=(148, 163, 184, 255))

    f_t = load_font("Inter-ExtraBold.otf", 24)
    d.text((x0 + 24, y0 + bar_h + 16), (title or "Motion Graphics")[:38], font=f_t, fill=(238, 243, 250, 255))
    f_s = load_font("Inter-ExtraBold.otf", 16)
    d.text((x0 + 24, y0 + bar_h + 52), f"✦ {subtitle or 'Generado con Sistema de Diseño Stargety'}", font=f_s, fill=_hex_to_rgba(accent_hex, 255))

    if out_path:
        base.save(out_path, format="PNG")
    return out_path or base


def render_brand_logo_overlay(
    logo_variant: str = "logo-light",
    target_width: int = 160,
    opacity: float = 0.90,
    accent_hex: str = "#B2DD4C",
    out_path: Optional[Path] = None,
) -> Optional[Path]:
    """
    Prepara el logo o isotipo oficial de Stargety (o cualquier PNG/Logo subido por el usuario 'custom:archivo.png')
    como overlay PNG con transparencia y tamaño exacto:
    - 'logo-light': logo-light.png (Logo Stargety blanco para fondos oscuros/video)
    - 'logo-dark': logo-dark.png (Logo Stargety oscuro para fondos claros)
    - 'isotipo-blanco': isotipo-blanco2.png (Isotipo 4 nodos blanco)
    - 'isotipo-negro': isotipo-negro.png (Isotipo 4 nodos oscuro)
    - 'glass-pill': Pastilla Glass Frost (#0b1120 + borde #b2dd4c) con el logo oficial de Stargety dentro
    - 'custom:<filename>': Imagen PNG/JPG/WEBP subida por el usuario
    """
    ensure_dirs()
    raw_variant = str(logo_variant or "none").strip()
    variant = raw_variant.lower()
    if variant in ("none", "", "false", "0"):
        return None

    is_pill = (variant == "glass-pill")
    src_path = None
    if raw_variant.startswith("custom:"):
        custom_name = Path(raw_variant.split(":", 1)[1]).name
        cand = CUSTOM_ILLUST_DIR / custom_name
        if cand.is_file():
            src_path = cand
    elif raw_variant.startswith("custom_pill:"):
        custom_name = Path(raw_variant.split(":", 1)[1]).name
        cand = CUSTOM_ILLUST_DIR / custom_name
        if cand.is_file():
            src_path = cand
            is_pill = True
    else:
        file_map = {
            "logo-light": "logo-light.png",
            "logo-dark": "logo-dark.png",
            "isotipo-blanco": "isotipo-blanco2.png",
            "isotipo-negro": "isotipo-negro.png",
            "glass-pill": "logo-light.png",
        }
        fname = file_map.get(variant, "logo-light.png")
        cand = BRAND_ILLUST_DIR / fname
        if cand.is_file():
            src_path = cand

    if src_path is None or not src_path.is_file():
        return None

    im = Image.open(src_path).convert("RGBA")
    target_w = max(40, min(560, int(target_width)))
    ratio = target_w / max(1, im.width)
    target_h = max(18, int(round(im.height * ratio)))
    im = im.resize((target_w, target_h), Image.Resampling.LANCZOS)

    alpha_factor = max(0.15, min(1.0, float(opacity)))
    if alpha_factor < 0.99:
        r, g, b, a = im.split()
        a = a.point(lambda p: int(round(p * alpha_factor)))
        im = Image.merge("RGBA", (r, g, b, a))

    if is_pill:
        pad_x, pad_y = 26, 14
        pw = target_w + pad_x * 2
        ph = target_h + pad_y * 2
        canvas = Image.new("RGBA", (pw + 16, ph + 16), (0, 0, 0, 0))
        d = ImageDraw.Draw(canvas)
        d.rounded_rectangle(
            [8, 8, 8 + pw, 8 + ph],
            radius=ph // 2,
            fill=(11, 17, 32, int(round(225 * alpha_factor))),
            outline=_hex_to_rgba(accent_hex, int(round(150 * alpha_factor))),
            width=2,
        )
        canvas.alpha_composite(im, (8 + pad_x, 8 + pad_y))
    else:
        canvas = Image.new("RGBA", (target_w + 16, target_h + 16), (0, 0, 0, 0))
        canvas.alpha_composite(im, (8, 8))

    if out_path is None:
        safe_v = re.sub(r"[^\w\-]", "_", variant)
        out_path = ILLUST_DIR / f"brand_overlay_{safe_v}.png"
    canvas.save(out_path)
    return out_path


def render_hook_or_cta_banner(
    text: str,
    style_preset: str = "stargety",
    accent_hex: str = "#B2DD4C",
    primary_hex: str = "#EEF3FA",
    hook_tag: str = "",
    hook_style: str = "card_stargety",
    hook_icon: str = "auto",
    uppercase: bool = True,
    is_cta: bool = False,
    width: int = 920,
    font_size: int = 42,
    out_path: Optional[Path] = None,
) -> Path:
    """
    Diseñador de Gancho Gráfico (Hook) y CTA hecho a medida:
    - Incluye el estilo por defecto de marca 'card_stargety' (Glass Frost: #0b1120 + #b2dd4c + Inter-ExtraBold)
    - Soporta tamaño de fuente ajustable (`font_size`), etiqueta superior opcional (`hook_tag`), e iconos/PNGs propios.
    """
    clean = (text or "").strip()
    tag_clean = (hook_tag or "").strip()
    if uppercase:
        clean = clean.upper()
        tag_clean = tag_clean.upper()

    main_fs = max(22, min(76, int(font_size or 42)))
    tag_fs = max(15, int(round(main_fs * 0.48)))
    f_main = load_font("Inter-ExtraBold.otf", main_fs)
    f_tag = load_font("Inter-Bold.otf", tag_fs)

    words = clean.split()
    lines = []
    cur = ""
    max_c = max(12, int(round(22 * (42.0 / main_fs))))
    for w in words:
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= max_c:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    lines = lines[:3] if lines else [clean[:28]]

    dummy = Image.new("RGBA", (10, 10))
    dd = ImageDraw.Draw(dummy)
    line_sizes = [dd.textbbox((0, 0), ln, font=f_main) for ln in lines]
    max_lw = max((b[2] - b[0]) for b in line_sizes) if line_sizes else 300
    line_h = max((b[3] - b[1]) for b in line_sizes) if line_sizes else 46

    tag_w, tag_h = 0, 0
    if tag_clean:
        tb_tag = dd.textbbox((0, 0), tag_clean, font=f_tag)
        tag_w = (tb_tag[2] - tb_tag[0]) + 28
        tag_h = (tb_tag[3] - tb_tag[1]) + 18

    # Resolver icono a medida
    resolved_icon_key = None
    if hook_icon and hook_icon not in ("none", "auto"):
        resolved_icon_key = hook_icon
    elif hook_icon == "auto":
        ik, _ = detect_icon_for_text(clean + " " + tag_clean)
        if not ik and (hook_style == "card_stargety" or style_preset == "stargety"):
            resolved_icon_key = "stargety_iso_white"
        else:
            resolved_icon_key = ik

    icon_sz = 68 if resolved_icon_key else 0
    icon_im = load_illustration_image(resolved_icon_key, icon_sz, accent_hex) if resolved_icon_key else None
    if icon_im is None:
        icon_sz = 0

    content_w = max(max_lw, tag_w + 24)
    box_w = min(width, max(390, content_w + (icon_sz + 32 if icon_sz else 0) + 78))
    box_h = max(108, len(lines) * (line_h + 10) + tag_h + 46)
    pad = 22

    canvas = Image.new("RGBA", (box_w + pad * 2, box_h + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)

    # Modo 'text_only': Texto libre con contorno grueso y sombra, sin caja de fondo
    if hook_style == "text_only":
        ty = pad + 10
        if tag_clean:
            tb_t = d.textbbox((0, 0), tag_clean, font=f_tag)
            tw_t = tb_t[2] - tb_t[0]
            tx_t = pad + (box_w - tw_t) // 2
            d.text((tx_t, ty), tag_clean, font=f_tag, fill=_hex_to_rgba(accent_hex, 255),
                   stroke_width=4, stroke_fill=(11, 17, 32, 255))
            ty += tag_h + 6
        for idx, ln in enumerate(lines):
            b = line_sizes[idx]
            lw = b[2] - b[0]
            tx = pad + (box_w - lw) // 2
            d.text((tx, ty - b[1]), ln, font=f_main, fill=_hex_to_rgba(primary_hex, 255),
                   stroke_width=7, stroke_fill=(11, 17, 32, 255))
            ty += line_h + 10
        if out_path is None:
            out_path = ILLUST_DIR / "temp_hook.png"
        canvas.save(out_path)
        return out_path

    # Sombra / Glow
    shadow = Image.new("RGBA", (box_w + pad * 2, box_h + pad * 2), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    shadow_col = _hex_to_rgba(accent_hex, 75) if hook_style == "card_stargety" else (0, 0, 0, 150)
    sd.rounded_rectangle([pad, pad + 6, pad + box_w, pad + box_h + 6], radius=28, fill=shadow_col)
    shadow = shadow.filter(ImageFilter.GaussianBlur(13))
    canvas.alpha_composite(shadow)
    d = ImageDraw.Draw(canvas)

    # Colores según el diseño elegido
    if hook_style == "card_stargety":
        bg_fill = (11, 17, 32, 240)
        text_fill = (238, 243, 250, 255)
        tag_fill = _hex_to_rgba(accent_hex, 255)
        border_fill = _hex_to_rgba(accent_hex, 165)
    elif hook_style == "card_editorial":
        bg_fill = (253, 248, 245, 248)
        text_fill = (20, 18, 17, 255)
        tag_fill = _hex_to_rgba(accent_hex, 255)
        border_fill = _hex_to_rgba(accent_hex, 230)
    elif hook_style == "card_solid":
        bg_fill = _hex_to_rgba(accent_hex, 248)
        r, g, b_c, _ = bg_fill
        lum = (0.299 * r + 0.587 * g + 0.114 * b_c)
        text_fill = (11, 17, 32, 255) if lum > 140 else (255, 255, 255, 255)
        tag_fill = (11, 17, 32, 230) if lum > 140 else (255, 255, 255, 235)
        border_fill = (255, 255, 255, 235)
    else:
        bg_fill = (11, 17, 32, 242)
        text_fill = _hex_to_rgba(primary_hex, 255)
        tag_fill = _hex_to_rgba(accent_hex, 255)
        border_fill = _hex_to_rgba(accent_hex, 235)

    d.rounded_rectangle(
        [pad, pad, pad + box_w, pad + box_h],
        radius=28,
        fill=bg_fill,
        outline=border_fill,
        width=3 if hook_style == "card_stargety" else 4,
    )

    if icon_im is not None:
        ix = pad + 22
        iy = pad + (box_h - icon_sz) // 2
        if hook_style == "card_stargety":
            box_ic = icon_sz + 14
            bx0 = ix - 4
            by0 = pad + (box_h - box_ic) // 2
            d.rounded_rectangle(
                [bx0, by0, bx0 + box_ic, by0 + box_ic],
                radius=18,
                fill=_hex_to_rgba(accent_hex, 32),
                outline=_hex_to_rgba(accent_hex, 85),
                width=1,
            )
            canvas.alpha_composite(icon_im, (bx0 + (box_ic - icon_im.width) // 2, by0 + (box_ic - icon_im.height) // 2))
            tx_base = bx0 + box_ic + 18
        else:
            canvas.alpha_composite(icon_im, (ix, iy))
            tx_base = ix + icon_sz + 18
        avail_w = (pad + box_w) - tx_base - 22
    else:
        tx_base = pad + 28
        avail_w = box_w - 56

    total_th = len(lines) * line_h + (len(lines) - 1) * 10 + tag_h
    ty = pad + (box_h - total_th) // 2

    if tag_clean:
        tb_t = d.textbbox((0, 0), tag_clean, font=f_tag)
        tw_t = tb_t[2] - tb_t[0]
        tx_t = tx_base + (avail_w - tw_t) // 2 if icon_im is None else tx_base
        if hook_style in ("card_stargety", "banner_split"):
            pill_px = 14
            d.rounded_rectangle(
                [tx_t - pill_px, ty - 2, tx_t + tw_t + pill_px, ty + tag_h - 6],
                radius=(tag_h - 4) // 2,
                fill=_hex_to_rgba(accent_hex, 34),
                outline=_hex_to_rgba(accent_hex, 85),
                width=1,
            )
        d.text((tx_t, ty - tb_t[1] + 2), tag_clean, font=f_tag, fill=tag_fill)
        ty += tag_h + 4

    for idx, ln in enumerate(lines):
        b = line_sizes[idx]
        lw = b[2] - b[0]
        tx = tx_base + (avail_w - lw) // 2 if icon_im is None else tx_base
        # En 'card_stargety', resaltar la última línea en verde lima (#b2dd4c) cuando hay más de 1 línea
        line_color = _hex_to_rgba(accent_hex, 255) if (hook_style == "card_stargety" and len(lines) > 1 and idx == len(lines) - 1) else text_fill
        d.text((tx, ty - b[1]), ln, font=f_main, fill=line_color)
        ty += line_h + 10

    if out_path is None:
        out_path = ILLUST_DIR / "temp_hook.png"
    canvas.save(out_path)
    return out_path


# ---------------------------------------------------------------------------
# Planificador de Ilustraciones y Tarjetas a Medida
# ---------------------------------------------------------------------------

def parse_custom_cards_input(custom_cards_raw, duration: float) -> List[dict]:
    """
    Soporta tanto JSON estructurado desde el Constructor Visual de Tarjetas:
      [{"icon": "ai", "title": "Mi texto", "badge": "Opcional", "start": 1.5, "end": 4.5}, ...]
    como texto separado por '|' o saltos de línea:
      "icono:Título::Badge@inicio-fin" o simplemente "Título 1 | Título 2"
    """
    if not custom_cards_raw:
        return []
    raw_str = str(custom_cards_raw).strip()
    if not raw_str:
        return []

    parsed = []
    if raw_str.startswith("["):
        try:
            arr = json.loads(raw_str)
            if isinstance(arr, list):
                for item in arr:
                    if isinstance(item, dict) and (str(item.get("title") or "").strip() or str(item.get("icon") or "").strip()):
                        parsed.append({
                            "icon": str(item.get("icon") or "auto").strip(),
                            "title": str(item.get("title") or "").strip(),
                            "badge": str(item.get("badge") or "").strip(),
                            "start": float(item["start"]) if item.get("start") not in (None, "") else None,
                            "end": float(item["end"]) if item.get("end") not in (None, "") else None,
                        })
                return parsed
        except Exception:
            pass

    parts = re.split(r"[\n|]+", raw_str)
    for p in parts:
        s = p.strip()
        if not s:
            continue
        icon_k = "auto"
        badge_t = ""
        st_val, en_val = None, None

        # Extraer @inicio-fin opcional
        m_time = re.search(r"@(\d+(?:\.\d+)?)(?:-(\d+(?:\.\d+)?))?\s*$", s)
        if m_time:
            st_val = float(m_time.group(1))
            if m_time.group(2):
                en_val = float(m_time.group(2))
            s = s[:m_time.start()].strip()

        # Extraer ::Badge opcional
        if "::" in s:
            s, badge_t = s.split("::", 1)
            s, badge_t = s.strip(), badge_t.strip()

        # Extraer icono:Título opcional
        if ":" in s:
            cand_icon, rest = s.split(":", 1)
            if (cand_icon.strip().lower() in ILLUSTRATION_CATALOG
                    or cand_icon.strip() in STARGETY_BRAND_ASSETS
                    or cand_icon.strip().startswith("custom:")):
                icon_k = cand_icon.strip()
                s = rest.strip()

        s = re.sub(r"^0?\d+[\.\-\s]+", "", s).strip()
        if s:
            parsed.append({
                "icon": icon_k,
                "title": s,
                "badge": badge_t,
                "start": st_val,
                "end": en_val,
            })
    return parsed


def _rescale_png_if_needed(png_path: Path, scale_pct: float):
    factor = max(0.35, min(2.0, float(scale_pct or 100.0) / 100.0))
    if abs(factor - 1.0) < 0.03 or not png_path or not png_path.is_file():
        return
    try:
        im = Image.open(png_path).convert("RGBA")
        nw = max(32, int(round(im.width * factor)))
        nh = max(32, int(round(im.height * factor)))
        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
        im.save(png_path)
    except Exception:
        pass


def plan_illustrations(
    cues: List[dict],
    duration: float,
    mode: str = "auto",
    style_mode: str = "stargety_glass",
    custom_cards_raw: str = "",
    accent_hex: str = "#B2DD4C",
    temp_dir: Path = ILLUST_DIR,
    scale_pct: float = 100.0,
) -> List[dict]:
    """
    Planifica y renderiza las ilustraciones y tarjetas visuales a medida.
    - Soporta el estilo por defecto de marca 'stargety_glass' (Glass Frost), además de 'badge_pop', 'claude_card', 'icon_float', 'png_clean'.
    """
    if mode in ("none", "", "false", "0", False):
        return []

    temp_dir.mkdir(parents=True, exist_ok=True)
    events: List[dict] = []

    user_cards = parse_custom_cards_input(custom_cards_raw, duration)

    if mode in ("claude_stack", "cards_seq") or user_cards:
        cards_source = user_cards
        if not cards_source and cues:
            extracted = extract_custom_content_from_cues(cues, duration)
            cards_source = extracted.get("cards") or []

        if not cards_source:
            return []

        if mode == "claude_stack":
            items = cards_source[:5]
            n = len(items)
            start_base = min(0.6, duration * 0.05)
            end_all = max(start_base + 1.5, duration - 0.25)
            step_delay = min(1.1, max(0.35, (end_all - start_base) / max(n + 1, 2)))
            for idx, card in enumerate(items, start=1):
                title_txt = card["title"]
                ik = card.get("icon") or "auto"
                if ik == "auto":
                    ik, _ = detect_icon_for_text(title_txt)
                if not ik:
                    ik = FALLBACK_KEYS[(idx - 1) % len(FALLBACK_KEYS)]
                png = temp_dir / f"illust_stack_{idx}.png"
                if style_mode == "motion_metric":
                    render_growth_metric_card(
                        title=title_txt,
                        value=card.get("value") or card.get("badge") or "+145%",
                        badge_text=card.get("badge") or "METRIC KPI",
                        accent_hex=accent_hex,
                        out_path=png,
                    )
                elif style_mode == "motion_terminal":
                    render_terminal_card(
                        title=title_txt,
                        command_text=card.get("command") or title_txt,
                        output_text=card.get("badge") or "✔ 100% completado · 0 errores",
                        accent_hex=accent_hex,
                        out_path=png,
                    )
                elif style_mode == "motion_browser":
                    render_browser_card(
                        title=title_txt,
                        url_text=card.get("url") or "stargety.com",
                        subtitle=card.get("badge") or "Motion Graphics con Claude",
                        accent_hex=accent_hex,
                        out_path=png,
                    )
                elif style_mode == "stargety_glass":
                    render_stargety_glass_card(
                        index_num=idx,
                        title=title_txt,
                        icon_key=ik,
                        badge_text=card.get("badge") or "",
                        accent_hex=accent_hex,
                        width=820,
                        height=106,
                        out_path=png,
                    )
                elif style_mode in ("png_clean", "icon_float"):
                    render_badge_pop(title_txt, ik, accent_hex, style_mode=style_mode, badge_tag=card.get("badge") or "", out_path=png)
                else:
                    render_claude_card(
                        index_num=idx,
                        title=title_txt,
                        icon_key=ik,
                        badge_text=card.get("badge") or "",
                        accent_hex=accent_hex,
                        width=820,
                        height=106,
                        out_path=png,
                    )
                _rescale_png_if_needed(png, scale_pct)
                st = card["start"] if card.get("start") is not None else round(start_base + (idx - 1) * step_delay, 2)
                en = card["end"] if card.get("end") is not None else round(end_all, 2)
                events.append({
                    "png": png,
                    "start": st,
                    "end": en,
                    "stack_index": idx - 1,
                    "stack_total": n,
                    "mode": "claude_stack",
                })
            return events

        # Secuencial
        items = cards_source[:10]
        n = len(items)
        usable = max(1.5, duration - 0.8)
        slot = usable / max(n, 1)
        for idx, card in enumerate(items, start=1):
            title_txt = card["title"]
            ik = card.get("icon") or "auto"
            if ik == "auto":
                ik, _ = detect_icon_for_text(title_txt)
            if not ik:
                ik = FALLBACK_KEYS[(idx - 1) % len(FALLBACK_KEYS)]
            st = card["start"] if card.get("start") is not None else round(0.4 + (idx - 1) * slot, 2)
            en = card["end"] if card.get("end") is not None else round(min(duration - 0.15, st + min(slot - 0.12, 3.6)), 2)
            if en - st < 0.4:
                continue
            png = temp_dir / f"illust_seq_{idx}.png"
            if style_mode == "motion_metric":
                render_growth_metric_card(
                    title=title_txt,
                    value=card.get("value") or card.get("badge") or "+145%",
                    badge_text=card.get("badge") or "METRIC KPI",
                    accent_hex=accent_hex,
                    out_path=png,
                )
            elif style_mode == "motion_terminal":
                render_terminal_card(
                    title=title_txt,
                    command_text=card.get("command") or title_txt,
                    output_text=card.get("badge") or "✔ 100% completado · 0 errores",
                    accent_hex=accent_hex,
                    out_path=png,
                )
            elif style_mode == "motion_browser":
                render_browser_card(
                    title=title_txt,
                    url_text=card.get("url") or "stargety.com",
                    subtitle=card.get("badge") or "Motion Graphics con Claude",
                    accent_hex=accent_hex,
                    out_path=png,
                )
            elif style_mode == "stargety_glass":
                render_stargety_glass_card(idx, title_txt, ik, card.get("badge") or "", accent_hex, out_path=png)
            elif style_mode == "claude_card":
                render_claude_card(idx, title_txt, ik, card.get("badge") or "", accent_hex, out_path=png)
            else:
                render_badge_pop(title_txt, ik, accent_hex, style_mode=style_mode, badge_tag=card.get("badge") or "", out_path=png)
            _rescale_png_if_needed(png, scale_pct)
            events.append({
                "png": png,
                "start": st,
                "end": en,
                "idx": idx,
                "mode": "seq",
            })
        return events

    # Modo 'auto': Analizar subtítulos reales del video
    if not cues:
        return []

    last_end = 0.6
    min_gap = 2.8
    idx_counter = 0

    for cue in cues:
        st = float(cue.get("start", 0.0))
        en = float(cue.get("end", st + 2.0))
        if st < last_end:
            continue
        txt = cue.get("text") or ""
        ik, matched = detect_icon_for_text(txt)
        phrase = summarize_cue_phrase(txt, max_words=4)
        if not phrase:
            continue

        if not ik and (st - last_end) >= 5.0:
            ik = FALLBACK_KEYS[idx_counter % len(FALLBACK_KEYS)]

        if not ik:
            continue

        idx_counter += 1
        show_start = round(st, 2)
        show_end = round(min(duration - 0.2, max(en, st + 1.7), st + 3.2), 2)
        if show_end - show_start < 0.6:
            continue

        png = temp_dir / f"illust_auto_{idx_counter}.png"
        if style_mode == "stargety_glass":
            render_stargety_glass_card(idx_counter, phrase, ik, "", accent_hex, out_path=png)
        elif style_mode == "claude_card":
            render_claude_card(idx_counter, phrase, ik, "", accent_hex, out_path=png)
        else:
            render_badge_pop(phrase, ik, accent_hex, style_mode=style_mode, badge_tag="", out_path=png)
        _rescale_png_if_needed(png, scale_pct)

        events.append({
            "png": png,
            "start": show_start,
            "end": show_end,
            "idx": idx_counter,
            "mode": "auto",
        })
        last_end = show_end + min_gap
        if idx_counter >= 10:
            break

    return events
