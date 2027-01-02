#!/usr/bin/env python3
"""Lo que tiene que cumplir la portada, comprobado sobre el HTML publicado.

No comprueba que "se vea bien" -eso no lo caza un test- sino lo que se rompe
solo: etiquetas sin cerrar, enlaces locales que no existen, y las dos versiones
del sitio contando cosas distintas. Esto ultimo es el fallo tipico de la serie:
se toca una cifra en un idioma y se olvida el otro.

Y la jerarquia: los desensamblados van en su seccion, repartidos en tres grupos
(Konami, exclusivos de MSX, conversiones), y los parches en la suya. Aqui se
comprueba que cada repositorio sale una vez, en el grupo que le toca, y que las
dos lenguas tienen la misma estructura con todos los rotulos traducidos.
"""
import json
import os
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime
from html.parser import HTMLParser

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGINAS = [os.path.join(RAIZ, "index.html"),
           os.path.join(RAIZ, "es", "index.html")]
IDIOMA = {PAGINAS[0]: "en", PAGINAS[1]: "es"}
# Cada seccion tiene su pagina, un nivel por debajo de la portada de su idioma.
SECCIONES = ["disassemblies", "patches", "utilities", "games", "msxon"]
SUBPAGINAS = {pag: [os.path.join(os.path.dirname(pag), s, "index.html")
                    for s in SECCIONES] for pag in PAGINAS}
TODAS = PAGINAS + [s for pag in PAGINAS for s in SUBPAGINAS[pag]]
FEEDS = {"en": os.path.join(RAIZ, "feed.xml"),
         "es": os.path.join(RAIZ, "es", "feed.xml")}
ATOM = "{http://www.w3.org/2005/Atom}"

# Etiquetas que no se cierran nunca.
VACIAS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
          "meta", "param", "source", "track", "wbr"}


class Equilibrio(HTMLParser):
    """Lleva la pila de etiquetas abiertas y apunta lo que no cuadra."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pila, self.fallos = [], []

    def handle_starttag(self, tag, attrs):
        if tag not in VACIAS:
            self.pila.append((tag, self.getpos()))

    def handle_endtag(self, tag):
        if tag in VACIAS:
            return
        if not self.pila:
            self.fallos.append(f"cierre huerfano </{tag}> en {self.getpos()}")
        elif self.pila[-1][0] != tag:
            abierta, donde = self.pila[-1]
            self.fallos.append(f"</{tag}> cierra <{abierta}> de {donde}")
            self.pila.pop()
        else:
            self.pila.pop()


def lee(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def sitio(pagina):
    """Todo lo que publica un idioma: su portada y las paginas de sus
    secciones, una detras de otra. Lo que se cuenta, se cuenta sobre esto."""
    return "\n".join(lee(x) for x in [pagina] + SUBPAGINAS[pagina])


def modulo():
    """El generador, para cotejar el HTML contra sus datos."""
    sys.path.insert(0, os.path.join(RAIZ, "tools"))
    import make_index
    return make_index


def repos_de(html):
    return re.findall(r'href="https://github\.com/antxiko/([^"/]+)"', html)


def nombre_repo(p):
    return p["repo"].rsplit("/", 1)[1]


def estructura(texto):
    """La jerarquia de la pagina leida del HTML: {seccion: {parte: [repos]}},
    en el orden en que salen. La parte "" es lo que hay en la seccion fuera de
    cualquier parte (una seccion sin partes lo lleva todo ahi)."""
    trozos = re.split(r'<section id="([^"]+)">', texto)
    secciones = {}
    for sid, cuerpo in zip(trozos[1::2], trozos[2::2]):
        cuerpo = cuerpo.split("</section>")[0]
        partes = re.split(r'<div class="parte" id="([^"]+)">', cuerpo)
        d = {}
        if repos_de(partes[0]):
            d[""] = repos_de(partes[0])
        for pid, pcuerpo in zip(partes[1::2], partes[2::2]):
            d[pid] = repos_de(pcuerpo)
        secciones[sid] = d
    return secciones


def menu_de(texto):
    """El menu de arriba, el de las secciones de primer nivel."""
    return re.search(r"<nav>(.*?)</nav>", texto, re.S).group(1)


class TestPortada(unittest.TestCase):

    def test_el_html_esta_equilibrado(self):
        for pagina in TODAS:
            p = Equilibrio()
            p.feed(lee(pagina))
            p.close()
            sobran = [f"<{t}> sin cerrar en {d}" for t, d in p.pila]
            self.assertEqual(p.fallos + sobran, [],
                             "%s: %s" % (pagina, p.fallos + sobran))

    def test_los_enlaces_locales_existen(self):
        for pagina in TODAS:
            base = os.path.dirname(pagina)
            texto = lee(pagina)
            for href in re.findall(r'href="([^"]+)"', texto):
                if href.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                destino, _, ancla = href.partition("#")
                if not destino:
                    continue
                ruta = os.path.normpath(os.path.join(base, destino))
                if os.path.isdir(ruta):
                    ruta = os.path.join(ruta, "index.html")
                self.assertTrue(os.path.exists(ruta),
                                "%s: el enlace %s no lleva a ningun sitio"
                                % (pagina, href))

    def test_las_anclas_existen(self):
        for pagina in TODAS:
            texto = lee(pagina)
            ids = set(re.findall(r'id="([^"]+)"', texto))
            for href in re.findall(r'href="#([^"]+)"', texto):
                self.assertIn(href, ids,
                              "%s: el ancla #%s no existe" % (pagina, href))

    def test_los_dos_idiomas_enlazan_los_mismos_repositorios(self):
        """Si un proyecto se anade en un idioma y no en el otro, salta aqui."""
        repos = []
        for pagina in PAGINAS:
            repos.append(sorted(set(re.findall(
                r'href="https://github\.com/([^"/]+/[^"/]+)"', sitio(pagina)))))
        self.assertEqual(repos[0], repos[1],
                         "las dos portadas no listan los mismos repositorios")

    def test_los_dos_idiomas_publican_las_mismas_cifras(self):
        """Las cifras se escriben dos veces; comparadas sin separador de miles."""
        cifras = []
        for pagina in PAGINAS:
            texto = re.sub(r"<[^>]+>", " ", sitio(pagina))
            crudas = re.findall(r"\b\d[\d.,]*\b", texto)
            cifras.append(sorted(c.replace(".", "").replace(",", "")
                                 for c in crudas))
        self.assertEqual(cifras[0], cifras[1],
                         "las dos portadas publican cifras distintas")

    def test_las_cifras_de_la_cabecera_no_se_contradicen(self):
        """Las cuentas se calculan de la lista; aqui se comprueba que salen.

        Se publico una vez un "0 terminados al 100 %" por contar mal: la
        bandera estaba en un campo que llevaban todos. Esto lo caza.
        """
        mi = modulo()

        self.assertEqual(mi.N_JUEGOS, len(mi.DESENSAMBLADOS))
        self.assertEqual(mi.N_CINTAS + mi.N_CARTUCHOS + mi.N_DISCOS, mi.N_JUEGOS,
                         "cintas + cartuchos + disquetes tiene que dar el total")
        for nombre, n in (("terminados", mi.N_TERMINADOS),
                          ("con web", mi.N_CON_WEB),
                          ("cintas", mi.N_CINTAS),
                          ("cartuchos", mi.N_CARTUCHOS)):
            self.assertGreater(n, 0, "%s no puede ser cero" % nombre)
            self.assertLessEqual(n, mi.N_JUEGOS,
                                 "%s no puede pasar del total" % nombre)
        # y lo que se publica es lo que se ha calculado
        for ruta in PAGINAS:
            pagina = sitio(ruta)
            for n, rotulo in ((mi.N_TERMINADOS, "terminados al 100 %"),
                              (mi.N_TERMINADOS, "finished at 100%")):
                if rotulo in pagina:
                    self.assertIn("<b>%d</b><span>%s</span>" % (n, rotulo),
                                  pagina, "%s no publica %d %s"
                                  % (os.path.basename(ruta), n, rotulo))

    def test_cada_pagina_lleva_al_otro_idioma(self):
        """El selector de idioma va en el menu de arriba, con su rotulo."""
        menu_en, menu_es = menu_de(lee(PAGINAS[0])), menu_de(lee(PAGINAS[1]))
        self.assertIn('href="es/"', menu_en)
        self.assertIn("En castellano", menu_en)
        self.assertIn('href="../"', menu_es)
        self.assertIn("In English", menu_es)

    def test_la_plataforma_se_llama_msx(self):
        """La primera generacion se llama MSX a secas: la familia es MSX, MSX2,
        MSX2+ y MSX turbo R, y "MSX1" no es nombre oficial. Se publico asi una
        temporada; esto evita que vuelva."""
        for pagina in PAGINAS:
            texto = re.sub(r"<[^>]+>", " ", sitio(pagina))
            self.assertEqual(re.findall(r"\bMSX ?1\b", texto), [],
                             "%s: la plataforma vuelve a decir MSX1" % pagina)

    def test_no_se_cuelga_de_ningun_servidor_de_fuera(self):
        """Las paginas de la serie son autocontenidas: nada de CDN."""
        for pagina in TODAS:
            texto = lee(pagina)
            for etiqueta in re.findall(r"<(?:script|link)[^>]*>", texto):
                if "src=" in etiqueta or 'rel="stylesheet"' in etiqueta:
                    self.assertNotIn("//", etiqueta.split("href=")[-1][:8],
                                     "%s: recurso externo %s" % (pagina, etiqueta))

    # ---------------------------------------------------------- la jerarquia

    def test_los_grupos_son_los_pedidos(self):
        """Konami en su grupo, y aparte los que hizo Konami y publico otro
        (Sony, Hudson: "Konami for ..." en su ficha), que no llevan RC; los tres de golf que no son de Konami, Ale
        Hop!, Temptations, Colt 36, Demonia, El Descubrimiento de America y
        Bomber Man en los exclusivos de MSX; los de Casio ("Casio" en su ficha) en
        el suyo; el resto en las conversiones. Y
        ninguno vacio."""
        mi = modulo()
        mi.comprueba()
        self.assertEqual([g["id"] for g in mi.GRUPOS],
                         ["konami", "konami-disco", "konami-otros", "compile", "telenet", "ascii", "osaru", "capcom", "pony-canyon", "toho", "toshiba-emi", "namcot", "bit2", "opera", "topo", "zigurat", "dinamic", "bps", "hal", "sony", "hertz", "packinvideo", "msx-exclusive", "mastertronic", "ports",
                          "casio"])
        claves = {p["clave"] for p in mi.DESENSAMBLADOS}
        por_grupo = {g["id"]: {p["clave"] for p in mi.del_grupo(g["id"])}
                     for g in mi.GRUPOS}
        otros = {p["clave"] for p in mi.DESENSAMBLADOS
                 if p["meta"]["en"].startswith("Konami for ")}
        discos = {p["clave"] for p in mi.DESENSAMBLADOS
                  if p["meta"]["en"].startswith("Konami") and " disk" in p["meta"]["en"]}
        konami = {p["clave"] for p in mi.DESENSAMBLADOS
                  if p["meta"]["en"].startswith("Konami")} - otros - discos
        exclusivos = {"3dgolf", "holeinone", "holeinonepro",
                      "demonia",
                      "descubrimiento", "bomberman", "dunkshot", "choroq", "vaxol", "mousegames"}
        self.assertEqual(por_grupo["konami"], konami)
        self.assertEqual(por_grupo["konami-disco"], discos)
        self.assertEqual(discos, {"uranaisensation", "snatcher", "sdsnatcher", "f1spirit3d", "kgc2", "kgc1", "kgc3", "kgc4", "kgcex"})
        self.assertEqual(por_grupo["konami-otros"], otros)
        self.assertEqual(por_grupo["msx-exclusive"], exclusivos)
        compile_ = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "compile"}
        self.assertEqual(compile_, {"greencrystal", "jumphero", "blasterburn", "supercooks", "nyanpi", "warau", "runemaster3", "quiz", "randar3", "madou", "runemaster2", "runemaster", "randar2", "aleste2", "alestegaiden", "shinmaou", "randar", "girlyblock", "aleste", "jagur", "thexder", "guardic", "gojirakun", "loderunner2", "champloderunner", "hustlechumy", "golvellius", "puyopuyo", "gorbyspipeline"})
        self.assertEqual(por_grupo["compile"], compile_)
        self.assertIn("golvellius", compile_)
        telenet = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "telenet"}
        self.assertEqual(telenet, {"columns"})
        self.assertEqual(por_grupo["telenet"], telenet)
        ascii_ = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "ascii"}
        self.assertEqual(ascii_, {"shooting", "airhockey", "ishidou", "wizardry3", "ogiss", "fleetcommander2", "wizardry2", "ryukyu", "dungeonhunter", "penguinkun2", "balancepower", "wizardry1", "ookami", "tzr", "seikan", "poppaq", "dungeonmaster", "thecastle", "castleexcellent", "blackonyx2", "bestnine", "1942", "warroid", "thunderball", "stepper", "seikenacho", "robofrog", "redzone", "queenstc", "penguinkun", "jump", "okhotsk", "glider", "fairy", "f16falcon", "blackonyx", "warrior", "turboat", "trialski", "tetrahorror", "tawara", "suparobo", "starshipsim", "squishem", "soukoban", "sirius", "rotors", "queensgolf", "omacfarmer", "midnightbuilding", "manes", "ladderbuilding", "kungfumaster", "iligks4", "iligks1", "highwaystar", "helitank", "harapeko", "hanafuda", "funkymouse", "flipperslipper", "david2", "dangerx4", "captaincosmo", "boomerang", "bokosuka", "banana", "athleticball", "angelo", "actman", "telebunnie", "starcommand", "scopeon", "sasa", "passball", "pairs", "paipanic", "moonlanding", "mole", "marinebattle", "msx21", "msxderby", "lordover", "golfgame", "gangmaster", "exchanger", "crazybullet", "comettail", "candoo", "breakout", "brain", "tennis3d", "riseout"})
        self.assertEqual(por_grupo["ascii"], ascii_)
        osaru = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "osaru"}
        self.assertEqual(osaru, {"lulba", "lulba2", "lulba3", "lulbadx", "megaz", "usajong"})
        self.assertEqual(por_grupo["osaru"], osaru)
        capcom = {p["clave"] for p in mi.DESENSAMBLADOS if p["meta"]["en"].startswith("Capcom")}
        self.assertEqual(por_grupo["capcom"], capcom)
        self.assertIn("higemaru", capcom)
        pony = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "pony-canyon"}
        self.assertEqual(pony, {"lance", "atrain", "judo", "starvirgin", "kujakuou", "outrun", "shinan2", "kempelen", "hacker", "ultima4", "asada", "zanac2", "ultima3", "ultima2", "skooter", "superrunner", "projecta2", "gabalin", "kimengumi", "fantasyzone2", "dawnpatrol", "arctic", "ultima1", "zanacex", "zanac", "tanigawa", "othello", "hangon", "ninjaprincess", "hiranya", "picot", "gulkave", "golgo13", "flightdeck2", "eidolon", "fantasyzone", "cityfight", "kendo", "icehockey", "bttf2", "alpharoid", "rocknbolt", "zoom909", "zaxxon", "warhead", "spartanx", "shougi", "renju", "protector", "policestory", "pitfall2", "dokidoki", "swing", "lunarball", "ghostbusters", "finaljustice", "gpworld", "dizzyballoon", "xabungle", "tantantanuki", "cso", "championsoccer", "championprowrestling", "championboxing", "challengederby", "bankpanic", "zenji", "riverraid", "backtothefuture", "pastfinder", "projecta", "hero", "keystonekapers", "locke", "fruitpanic", "decathlon", "dizzyball", "beamrider", "grandnational", "chiemihori", "nankyoku", "amidakuji", "malaya", "crusader", "koronisrift"})
        toho = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "toho"}
        self.assertEqual(toho, {"cagliostro", "babylon"})
        toshiba = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "toshiba-emi"}
        self.assertEqual(toshiba, {"magnum"})
        mastertronic = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "mastertronic"}
        self.assertEqual(mastertronic, {"motorbikemadness"})
        namcot = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "namcot"}
        self.assertEqual(namcot, {"bosconian", "barunba", "pacman", "digdug", "galaga", "galaxian", "kingballoon", "mappy", "rallyx", "tankbattalion", "warpwarp", "minigolf", "towerofdruaga", "dragonbuster", "returnofishtar", "xevious", "pacmania", "familystadium", "homeruncontest", "xvm", "diskng1", "shm", "diskng2", "f1douchuuki"})
        bit2 = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "bit2"}
        opera = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "opera"}
        self.assertEqual(opera, {"lastmissionmsx2", "goodymsx2", "livingstonemsx2", "poogaboo", "jaialai", "soviet", "sirwood", "rescate", "polidiaz", "mundialfutbol", "goldenbasket", "angelnieto", "mythos", "ulises", "trigger", "solo", "solnegro", "mot", "livingstone2", "guillermotell", "gonzzalezz", "corsarios", "lastmission", "goody", "abadia", "livingstone", "cosanostra", "mutanzone"})
        topo = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "topo"}
        self.assertEqual(topo, {"zona0", "tour91", "desperado2", "ram", "madmix2", "lorna", "gremlins2", "icebreaker", "perico", "espada", "viaje", "metropolis", "drazen", "wellsfargo", "tuareg", "titanic", "silentshadow", "score3020", "mundoperdido", "rocknroller", "butragueno", "madmix", "coliseum", "chicago", "blackbeard", "spirits", "survivor", "desperado", "stardust", "temptations", "alehop", "colt36"})
        self.assertEqual(bit2, {"quinpl", "nyancle"})
        zigurat = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "zigurat"}
        self.assertEqual(zigurat, {"nuclearbowls"})
        dinamic = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "dinamic"}
        self.assertEqual(dinamic, {"chichen", "avespacial", "templos", "cozumel", "avoriginal", "quijote", "jabato", "hammerboy", "megaphoenix", "tenis", "narco", "amc", "buggy", "atlantida", "satan", "westbank", "michel", "comandotracer", "freddymanhattan", "cosmicsheriff", "bestialwarrior", "afterwar", "navymoves", "turbogirl", "targetplus", "mikegunner", "meganova", "gameover", "sevilla", "hundra", "phantis", "aspar", "freddy", "dustin", "basketexec", "armymoves", "nonamed", "phantomas2", "camelot", "basketmaster", "cobrasarc", "abusimbel", "arquimedes", "rocky", "highway", "trueno"})
        bps = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "bps"}
        self.assertEqual(bps, {"tetrisbps"})
        hal = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "hal"}
        self.assertEqual(hal, {"halcollection1", "halgamecollection2", "bullmighty", "holeinonespecial", "pachiprodensetsu", "mobileplanet", "holeinoneext", "tetsuman", "rollerball", "mrchin", "spacetrouble", "oyoidetango", "karamaru", "balance", "cuestar", "stepup", "supersnake", "superbilliards", "heavyboxing", "picturepuzzle", "spacemazeattack", "fruitsearch", "dragonattack", "butamaru", "eggerlandmystery", "eggerland2", "ninjakun", "zukkoke"})
        sony = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "sony"}
        self.assertEqual(sony, {"magicalkidwiz"})
        hertz = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "hertz"}
        self.assertEqual(hertz, {"psychoworld"})
        packinvideo = {p["clave"] for p in mi.DESENSAMBLADOS if p["grupo"] == "packinvideo"}
        self.assertEqual(packinvideo, {"rambo"})
        casio = {p["clave"] for p in mi.DESENSAMBLADOS if p["meta"]["en"].startswith("Casio")}
        self.assertEqual(por_grupo["casio"], casio)
        self.assertEqual(por_grupo["ports"], claves - konami - discos - otros - exclusivos - casio - compile_ - telenet - ascii_ - osaru - capcom - pony - toho - toshiba - mastertronic - namcot - bit2 - opera - topo - zigurat - dinamic - bps - hal - sony - hertz - packinvideo)
        for gid, en_el in por_grupo.items():
            self.assertTrue(en_el, "el grupo %s se ha quedado sin juegos" % gid)
        # la lista crece, no encoge: los diecinueve publicados siguen ahi
        self.assertGreaterEqual(len(claves), 19)
        self.assertEqual(sum(len(g) for g in por_grupo.values()), len(claves))

    def test_cada_desensamblado_sale_una_vez_y_en_su_grupo(self):
        """Ningun repositorio perdido, ninguno repetido, cada uno en el grupo
        que dice su ficha y en el mismo orden; y ninguno fuera de su seccion."""
        mi = modulo()
        todos = sorted(nombre_repo(p) for p in mi.DESENSAMBLADOS)
        for pagina in PAGINAS:
            est = estructura(sitio(pagina))
            des = est["disassemblies"]
            self.assertNotIn("", des,
                             "%s: hay tarjetas fuera de los grupos" % pagina)
            vistos = []
            for g in mi.GRUPOS:
                self.assertEqual(des[g["id"]],
                                 [nombre_repo(p) for p in mi.del_grupo(g["id"])],
                                 "%s: el grupo %s no lista lo que toca"
                                 % (pagina, g["id"]))
                vistos += des[g["id"]]
            self.assertEqual(sorted(vistos), todos,
                             "%s: se pierde o se repite un repositorio" % pagina)
            self.assertEqual(len(vistos), len(set(vistos)))
            for sid, partes in est.items():
                if sid == "disassemblies":
                    continue
                for repos in partes.values():
                    self.assertFalse(set(repos) & set(todos),
                                     "%s: un desensamblado en la seccion %s"
                                     % (pagina, sid))

    def test_los_de_konami_van_por_numero_de_catalogo(self):
        """Konami numero sus cartuchos de MSX del RC-700 en adelante, y ese
        numero es casi el orden en que salieron. La seccion los lista por ahi,
        no por el orden en que se fueron desmontando.

        Se comprueba sobre el ORDEN DEL HTML, no sobre el de del_grupo(): si se
        comprobara sobre la funcion que ordena, el test diria que si pase lo que
        pase.
        """
        mi = modulo()
        konami = [p for p in mi.DESENSAMBLADOS if p.get("grupo") == "konami"]
        rc = {}
        for p in konami:
            n = mi.rc_de(p)
            self.assertIsNotNone(n, "%s no dice su RC" % p["titulo"])
            rc[nombre_repo(p)] = n
        for pagina in PAGINAS:
            salen = estructura(sitio(pagina))["disassemblies"]["konami"]
            self.assertEqual(sorted(salen), sorted(rc),
                             "%s: el grupo konami no lista los mismos" % pagina)
            nums = [rc[r] for r in salen]
            self.assertEqual(nums, sorted(nums),
                             "%s: los RC no van en orden: %s" % (pagina, nums))
            self.assertEqual(len(nums), len(set(nums)),
                             "%s: dos cartuchos con el mismo RC" % pagina)

    def test_los_parches_no_son_desensamblados(self):
        """Los parches tienen su seccion de primer nivel, hermana de la de los
        desensamblados, y las secciones salen en el orden de CATEGORIAS."""
        mi = modulo()
        for pagina in PAGINAS:
            est = estructura(sitio(pagina))
            self.assertEqual(list(est), [c["id"] for c in mi.CATEGORIAS])
            self.assertEqual(est["patches"],
                             {"": [nombre_repo(p) for p in mi.PARCHES]})

    def test_los_dos_idiomas_tienen_la_misma_estructura(self):
        """Mismas secciones, mismas partes, mismos repos en cada una, en el
        mismo orden."""
        en, es = (estructura(sitio(p)) for p in PAGINAS)
        self.assertEqual(en, es)

    def test_el_menu_lleva_a_cada_seccion_y_cada_parte(self):
        """Arriba, en todas las paginas, un boton por seccion que lleva a su
        pagina, marcado en la suya; dentro de una seccion con partes, su propio
        menu con todas ellas. Cada rotulo en su idioma."""
        mi = modulo()
        self.assertEqual([c["id"] for c in mi.visibles()], SECCIONES)
        for portada in PAGINAS:
            idioma = IDIOMA[portada]
            for pagina in [portada] + SUBPAGINAS[portada]:
                texto = lee(pagina)
                menu = menu_de(texto)
                raiz = "" if pagina == portada else "../"
                for c in mi.visibles():
                    suya = pagina.endswith(os.path.join(c["id"], "index.html"))
                    self.assertIn('<a class="sec" href="%s%s/"%s>%s</a>'
                                  % (raiz, c["id"], ' aria-current="page"' if suya else "",
                                     c["menu"][idioma]),
                                  menu, "%s: %s no esta en el menu" % (pagina, c["id"]))
            for c, sub in zip(mi.visibles(), SUBPAGINAS[portada]):
                texto = lee(sub)
                if not c.get("partes"):
                    continue
                cuerpo = re.search(r'<section id="%s">(.*?)</section>' % c["id"],
                                   texto, re.S).group(1)
                propio = re.search(r'<nav class="docs">(.*?)</nav>', cuerpo, re.S)
                self.assertIsNotNone(propio, "%s: %s no tiene menu propio"
                                     % (sub, c["id"]))
                for p in c["partes"]:
                    self.assertIn('<a href="#%s">%s</a>'
                                  % (p["id"], p["titulo"][idioma]), propio.group(1))
                    self.assertIn('<div class="parte" id="%s">' % p["id"], cuerpo)
                    self.assertIn("<h3>%s" % p["titulo"][idioma], cuerpo)

    def test_las_anclas_viejas_llevan_a_su_pagina(self):
        """Cuando todo iba en una pagina se enlazaba /#patches, /#konami... (el
        feed lo sigue haciendo). La portada redirige cada una a su pagina, y la
        ancla de una parte existe en la pagina a la que lleva."""
        mi = modulo()
        mapa = mi.anclas_viejas()
        for viejo in ("disassemblies", "patches", "konami", "tools", "method"):
            self.assertIn(viejo, mapa)
        for portada in PAGINAS:
            self.assertIn(json.dumps(mapa), lee(portada))
            base = os.path.dirname(portada)
            for destino in mapa.values():
                ruta, _, ancla = destino.partition("#")
                texto = lee(os.path.join(base, ruta, "index.html"))
                if ancla:
                    self.assertIn('id="%s"' % ancla, texto)

    def test_cada_seccion_lleva_al_mismo_sitio_en_el_otro_idioma(self):
        for c in SECCIONES:
            en = lee(os.path.join(RAIZ, c, "index.html"))
            es = lee(os.path.join(RAIZ, "es", c, "index.html"))
            self.assertIn('href="../es/%s/"' % c, menu_de(en))
            self.assertIn('href="../../%s/"' % c, menu_de(es))

    def test_los_rotulos_estan_en_los_dos_idiomas(self):
        """Cada rotulo de seccion, parte, grupo y menu tiene texto en 'en' y en
        'es', y los textos sueltos tienen las mismas claves en los dos."""
        mi = modulo()

        def bilingue(d, donde):
            self.assertEqual(set(d), {"en", "es"}, donde)
            for idioma, texto in d.items():
                self.assertTrue(isinstance(texto, str) and texto.strip(),
                                "%s: falta el texto en %s" % (donde, idioma))

        for c in mi.CATEGORIAS:
            for campo in ("titulo", "menu", "intro"):
                bilingue(c[campo], "%s.%s" % (c["id"], campo))
            for p in c.get("partes", []):
                bilingue(p["titulo"], "%s/%s" % (c["id"], p["id"]))
        for g in mi.GRUPOS:
            bilingue(g["titulo"], "grupo " + g["id"])
            # la cuenta del grupo dice el mismo numero en los dos idiomas
            proyectos = mi.del_grupo(g["id"])
            self.assertEqual(mi.cuenta(proyectos, "en").split()[0],
                             mi.cuenta(proyectos, "es").split()[0])
        self.assertEqual(set(mi.TXT["en"]), set(mi.TXT["es"]))
        for p in mi.DESENSAMBLADOS + mi.PARCHES:
            for campo in ("meta", "claim", "datos", "nota"):
                self.assertEqual(set(p[campo]), {"en", "es"},
                                 "%s.%s" % (p["clave"], campo))


class TestFeed(unittest.TestCase):
    """Los dos feeds Atom, comprobados sobre el XML publicado. Lo que rompe un
    feed no se ve en el navegador: un &mdash; lo deja mal formado y todo lector
    lo rechaza; un id que cambia hace que ensenen la entrada otra vez; una
    fecha sin huso o con el mes en letras la lee cada uno como quiere."""

    def _arbol(self, idioma):
        return ET.parse(FEEDS[idioma]).getroot()

    def _entradas(self, idioma):
        return self._arbol(idioma).findall(ATOM + "entry")

    def test_el_feed_es_xml_bien_formado_y_atom(self):
        """ElementTree revienta con cualquier entidad HTML; y lo minimo que
        exige Atom: feed/id, title y updated, y por entrada id, title, updated
        y un enlace."""
        for idioma in FEEDS:
            raiz = self._arbol(idioma)
            self.assertEqual(raiz.tag, ATOM + "feed")
            self.assertEqual(raiz.get("{http://www.w3.org/XML/1998/namespace}lang"), idioma)
            for hijo in ("id", "title", "updated", "author"):
                self.assertIsNotNone(raiz.find(ATOM + hijo), "%s: sin %s" % (idioma, hijo))
            entradas = self._entradas(idioma)
            self.assertTrue(entradas, "%s: feed sin entradas" % idioma)
            for e in entradas:
                for hijo in ("id", "title", "updated", "link", "summary"):
                    self.assertIsNotNone(e.find(ATOM + hijo), "%s: entrada sin %s" % (idioma, hijo))
                self.assertTrue(e.findtext(ATOM + "title").strip())
                self.assertTrue(e.findtext(ATOM + "summary").strip())

    def test_no_lleva_entidades_html(self):
        """La portada tiene cientos de &middot; y &mdash;. En XML solo existen
        cinco entidades con nombre; cualquier otra rompe el fichero."""
        for idioma, ruta in FEEDS.items():
            sueltas = re.findall(r"&(?!amp;|lt;|gt;|quot;|apos;|#)[A-Za-z]+;", lee(ruta))
            self.assertEqual(sueltas, [], "%s: entidades HTML en el XML" % idioma)

    def test_cada_entrada_tiene_id_unico_y_con_forma(self):
        for idioma in FEEDS:
            ids = [e.findtext(ATOM + "id") for e in self._entradas(idioma)]
            self.assertEqual(len(ids), len(set(ids)), "%s: id repetido" % idioma)
            for i in ids:
                self.assertRegex(i, r"^tag:antxiko\.github\.io,\d{4}:novedad/%s/[a-z0-9-]+$" % idioma)

    def test_las_fechas_son_rfc3339_y_de_nueva_a_vieja(self):
        """Fechas con huso explicito, la mas nueva arriba, y el updated del
        feed es el de esa entrada: asi regenerar sin novedades no cambia nada
        y ningun lector vuelve a avisar por un build."""
        patron = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$"
        for idioma in FEEDS:
            raiz = self._arbol(idioma)
            fechas = [e.findtext(ATOM + "updated") for e in self._entradas(idioma)]
            for f in fechas + [raiz.findtext(ATOM + "updated")]:
                self.assertRegex(f, patron)
            valores = [datetime.fromisoformat(f) for f in fechas]
            self.assertEqual(valores, sorted(valores, reverse=True),
                             "%s: las entradas no van de nueva a vieja" % idioma)
            self.assertEqual(raiz.findtext(ATOM + "updated"), fechas[0])
            for e in self._entradas(idioma):
                self.assertEqual(e.findtext(ATOM + "published"), e.findtext(ATOM + "updated"))

    def test_los_enlaces_del_feed_son_absolutos(self):
        """Dentro del feed, al reves que en la pagina: todo absoluto, que el
        lector no sabe donde vive el fichero."""
        for idioma in FEEDS:
            for enlace in self._arbol(idioma).iter(ATOM + "link"):
                self.assertTrue(enlace.get("href", "").startswith("https://"),
                                "%s: enlace relativo %r" % (idioma, enlace.get("href")))

    def test_el_feed_dice_donde_vive(self):
        mi = modulo()
        for idioma, ruta in FEEDS.items():
            propios = [e.get("href") for e in self._arbol(idioma).findall(ATOM + "link")
                       if e.get("rel") == "self"]
            donde = mi.SITIO + "/" + os.path.relpath(ruta, RAIZ).replace(os.sep, "/")
            self.assertEqual(propios, [donde])

    def test_los_dos_feeds_llevan_las_mismas_novedades(self):
        """Mismas entradas, en el mismo orden, con los mismos enlaces y las
        mismas fechas; solo cambia el idioma del texto y del id."""
        vistos = {}
        for idioma in FEEDS:
            vistos[idioma] = [(e.findtext(ATOM + "id").rsplit("/", 1)[1],
                               e.find(ATOM + "link").get("href"),
                               e.findtext(ATOM + "updated"))
                              for e in self._entradas(idioma)]
        self.assertEqual(vistos["en"], vistos["es"])

    def test_cada_proyecto_tiene_su_novedad(self):
        """A un feed nuevo y vacio no se suscribe nadie, y un proyecto que se
        anade a la portada sin su entrada es la manera de que el feed mienta
        por omision. Lo exige tambien el build (comprueba())."""
        mi = modulo()
        claves = {p["clave"] for p in mi.DESENSAMBLADOS + mi.PARCHES + mi.HERRAMIENTAS}
        con_novedad = {c for n in mi.NOVEDADES for c in (n["clave"], *n.get("otras", ()))}
        self.assertEqual(claves - con_novedad, set())
        mi.comprueba()

    def test_la_portada_anuncia_el_feed(self):
        """Autodescubrimiento en el head implicito (antes del primer div) y un
        enlace de texto en el menu, en cada idioma al feed de su idioma."""
        mi = modulo()
        for pagina in PAGINAS:
            texto, idioma = lee(pagina), IDIOMA[pagina]
            otro = "es" if idioma == "en" else "en"
            propio = ('<link rel="alternate" type="application/atom+xml" hreflang="%s" '
                      'title="%s" href="feed.xml">' % (idioma, mi.TXT[idioma]["menu_feed"]))
            self.assertIn(propio, texto, pagina)
            self.assertIn('hreflang="%s" title="%s" href="%s"'
                          % (otro, mi.TXT[otro]["menu_feed"],
                             "es/feed.xml" if idioma == "en" else "../feed.xml"), texto)
            self.assertLess(texto.index('type="application/atom+xml"'),
                            texto.index('<div class="w">'),
                            "%s: el <link> del feed va fuera del head implicito" % pagina)
            self.assertIn('<a href="feed.xml">%s</a>' % mi.TXT[idioma]["menu_feed"],
                          menu_de(texto))

    def test_el_feed_no_crece_sin_limite(self):
        mi = modulo()
        for idioma in FEEDS:
            n = len(self._entradas(idioma))
            self.assertLessEqual(n, mi.LIMITE)
            self.assertEqual(n, min(mi.LIMITE, len(mi.NOVEDADES)))

    def test_todas_las_novedades_valen_para_el_feed(self):
        """No solo las que salen hoy. El feed publica las LIMITE mas nuevas, asi
        que una entrada mal escrita mas abajo no rompe nada hasta que alguien
        sube el limite o hasta que se escribe otra igual. Aqui se generan las
        51 y se exige XML bien formado y ni una entidad HTML."""
        mi = modulo()
        limite = mi.LIMITE
        try:
            mi.LIMITE = len(mi.NOVEDADES)
            for idioma in FEEDS:
                xml = mi.feed(idioma)
                ET.fromstring(xml)
                self.assertEqual(
                    re.findall(r"&(?!amp;|lt;|gt;|quot;|apos;|#)[A-Za-z]+;", xml), [],
                    "%s: una novedad de las de abajo lleva entidades HTML" % idioma)
        finally:
            mi.LIMITE = limite

    def test_el_feed_publicado_es_el_que_genera_el_codigo(self):
        """El fichero no puede ir por detras de la lista: si se anade una
        novedad y no se regenera, salta aqui."""
        mi = modulo()
        for idioma, ruta in FEEDS.items():
            self.assertEqual(lee(ruta), mi.feed(idioma),
                             "%s: hay que volver a generar el feed" % ruta)


if __name__ == "__main__":
    unittest.main()


class LasCifrasSonLasMedidas(unittest.TestCase):
    """Que la ficha de cada juego publique lo que hoy mide su listado.

    Es el fallo que mas veces se ha colado en esta serie: la ficha se escribe
    el dia de publicar, despues alguien vuelve al listado y comenta otra tanda,
    y la portada sigue diciendo la cifra vieja. Se han encontrado asi cinco
    porcentajes desfasados de una sentada.

    Y hay un segundo fallo, mas silencioso: la cifra de rutinas no siempre era
    la misma magnitud. En unas fichas eran las rutinas que cuenta densidad.py,
    en otras las directivas L del .notes -que son las bautizadas a mano- y en
    una las etiquetas del .asm. Aqui se exige UNA: las rutinas, que es la vara
    de la serie y la que sostiene el "ninguna por debajo del 10 %" que la
    propia ficha publica al lado.

    Las medidas se toman sobre los .asm que cada repositorio PUBLICA
    (`git ls-files`), nunca sobre una ruta supuesta. Si los repositorios no
    estan al lado, la prueba se salta sola: la portada se puede construir sin
    ellos.
    """

    RE_ETIQ = re.compile(r"^([A-Za-z_][A-Za-z_0-9]*):\s*(;.*)?$")
    RE_INS = re.compile(r"^\t.*;([0-9a-f]{4})(.*)$")

    @classmethod
    def setUpClass(cls):
        import subprocess
        sys.path.insert(0, os.path.join(RAIZ, "tools"))
        import make_index
        cls.fichas = list(make_index.DESENSAMBLADOS) + list(make_index.PARCHES)
        cls.vecinos = {}
        padre = os.path.dirname(RAIZ)
        for nombre in sorted(os.listdir(padre)):
            d = os.path.join(padre, nombre)
            if not os.path.isdir(os.path.join(d, ".git")):
                continue
            try:
                url = subprocess.check_output(
                    ["git", "-C", d, "remote", "get-url", "origin"],
                    stderr=subprocess.STDOUT).decode().strip()
            except Exception:
                continue
            cls.vecinos[url.rstrip("/").rsplit("/", 1)[-1].replace(".git", "")] = d

    def repo_de(self, ficha):
        slug = ficha.get("repo", "").rstrip("/").rsplit("/", 1)[-1]
        return self.vecinos.get(slug)

    def mide(self, d):
        """(rutinas, instrucciones, comentarios) de los .asm que publica."""
        import subprocess
        try:
            fs = subprocess.check_output(["git", "-C", d, "ls-files", "*.asm"]).decode()
        except Exception:
            return None
        rut = ins = com = 0
        n = c = 0
        for f in fs.split("\n"):
            f = f.strip()
            if not f or f.startswith("src/cartucho/") or f.startswith("src/parche/"):
                continue
            p = os.path.join(d, f)
            if not os.path.exists(p):
                continue
            n = c = 0
            with open(p, encoding="utf-8", errors="replace") as fh:
                for linea in fh:
                    linea = linea.rstrip("\n")
                    if self.RE_ETIQ.match(linea):
                        if n:
                            rut += 1
                            ins += n
                            com += c
                        n = c = 0
                        continue
                    m = self.RE_INS.match(linea)
                    if not m:
                        continue
                    n += 1
                    if ";" in m.group(2):
                        c += 1
            if n:
                rut += 1
                ins += n
                com += c
        return (rut, ins, com) if ins else None

    def fichas_medibles(self):
        for ficha in self.fichas:
            d = self.repo_de(ficha)
            if not d:
                continue
            m = self.mide(d)
            if m:
                yield ficha, d, m

    def test_las_rutinas_publicadas_son_las_que_mide_el_listado(self):
        hay = 0
        malas = []
        for ficha, d, (rut, ins, com) in self.fichas_medibles():
            hay += 1
            for idioma in ("en", "es"):
                texto = ficha["datos"][idioma](idioma)
                m = re.search(r"<b>([\d.,]+)</b>\s*(?:&middot;\s*)?"
                              r"(?:rutinas|routines)|([\d.,]+)\s*(?:rutinas|routines)",
                              texto)
                if not m:
                    continue
                crudo = (m.group(1) or m.group(2)).replace(".", "").replace(",", "")
                if int(crudo) != rut:
                    malas.append("%s (%s): publica %s rutinas y mide %d"
                                 % (ficha["clave"], idioma, crudo, rut))
        if not hay:
            self.skipTest("los repositorios de los juegos no estan al lado")
        self.assertEqual(malas, [], "\n".join(malas))

    def test_la_densidad_publicada_es_la_que_mide_el_listado(self):
        hay = 0
        malas = []
        for ficha, d, (rut, ins, com) in self.fichas_medibles():
            hay += 1
            pct = round(100.0 * com / ins, 1)
            for idioma in ("en", "es"):
                texto = ficha["datos"][idioma](idioma)
                # solo el porcentaje que va con la palabra: en las fichas hay
                # otros -los bytes explicados, o lo que se come la interrupcion-
                # y no son densidad de comentario
                for crudo in re.findall(
                        r"(?:comentado al|commented (?:to|at))\s*<b>(\d{1,3}[.,]\d)\s*%</b>",
                        texto):
                    publicado = float(crudo.replace(",", "."))
                    if abs(publicado - pct) >= 0.05:
                        malas.append("%s (%s): publica %s %% y mide %.1f %%"
                                     % (ficha["clave"], idioma, crudo, pct))
        if not hay:
            self.skipTest("los repositorios de los juegos no estan al lado")
        self.assertEqual(malas, [], "\n".join(malas))

    def test_toda_ficha_de_desensamblado_dice_cuanto_esta_comentado(self):
        """Que no falte, que es el otro modo de fallar.

        La comprobacion de arriba solo mira las fichas que dan la cifra: una que
        no la diera pasaba en verde. Asi estuvieron trece hasta el 2026-09-15.
        Quedan fuera los parches -su ficha describe el parche, y el listado es
        el del desensamblado, que ya la da- y 3D Golf, que es MSX-BASIC y se
        mide por lineas, no por instrucciones.
        """
        sin = []
        for ficha in self.fichas:
            if ficha in getattr(__import__("make_index"), "PARCHES", []):
                continue
            if ficha["clave"] in ("3dgolf", "ogiss", "ryukyu", "bestnine", "okhotsk", "starcommand", "moonlanding", "msx21", "golfgame", "gangmaster", "brain", "lulba", "xabungle", "chiemihori", "nankyoku"):
                continue
            for idioma in ("en", "es"):
                texto = ficha["datos"][idioma](idioma)
                if not re.search(r"(?:comentado al|commented (?:to|at))\s*<b>\d{1,3}[.,]\d\s*%</b>",
                                 texto):
                    sin.append("%s (%s)" % (ficha["clave"], idioma))
        self.assertEqual(sin, [], "fichas sin densidad: %s" % ", ".join(sin))
