#!/usr/bin/env python3
"""Genera la portada de antxiko.github.io en los dos idiomas.

    python3 tools/make_index.py

Escribe index.html (ingles) y es/index.html (castellano), y la pagina de cada
seccion en los dos idiomas. El diseno es el de la
serie de desensamblados: la hoja de estilo se importa tal cual de
tools/estilo_web.py (el mismo fichero que usan las webs de los juegos) y aqui
solo se anade lo propio de una portada de indice: la tarjeta de proyecto.

TODOS los datos de cada proyecto salen de su repositorio local: las cifras y las
frases, de su README; la URL del repositorio, de su remote de git; y la URL de su
web, del remote mas la existencia de docs/index.html. Un proyecto sin web se
queda sin enlace de web, y no se inventa ninguna.

El sitio son secciones de primer nivel (CATEGORIAS: hoy los desensamblados y
los parches), cada una en su pagina: <id>/index.html y es/<id>/index.html. La
portada lleva la cabecera, el menu (un boton por seccion) y de cada seccion su
rotulo, su intro y la puerta a su pagina. Las anclas viejas de cuando todo iba
en una pagina (/#patches, /#konami, /#tools...) las redirige un script de la
portada a su pagina. Una seccion sin proyectos no sale ni en el menu.
Una seccion puede ir en partes: la de los desensamblados lleva las cifras, tres
grupos de juegos (Konami, exclusivos de MSX, conversiones), el metodo y la serie
por dentro (HERRAMIENTAS), y cada juego dice su grupo en el campo 'grupo'. Para
anadir otra clase de proyecto: otra lista con los mismos campos que
DESENSAMBLADOS y otra entrada en CATEGORIAS. El menu, las secciones y sus
partes se generan de esas listas.

Y escribe los dos feeds Atom, feed.xml (ingles) y es/feed.xml (castellano), de
la lista NOVEDADES: una entrada por publicacion, escrita a mano en el mismo
commit que pone el proyecto en la portada. El feed es XML, asi que ningun texto
de la portada llega a el sin pasar por texto_plano(): las entidades HTML
(&middot;, &mdash;...) no existen en XML y romperian el fichero entero.
"""

import html
import json
import os
import re
import sys
from datetime import datetime
from xml.sax import saxutils

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from estilo_web import ESTILO

USUARIO = "antxiko"
SITIO = "https://antxiko.github.io"   # sin barra final: se le pegan las rutas
DOMINIO = SITIO.split("//", 1)[1]      # para los id tag: del feed
LIMITE = 20                            # entradas que salen al feed; el resto se queda en la lista

# Lo unico que se anade a la hoja de estilo de la serie: la tarjeta de proyecto
# y los botones de seccion del menu de arriba.
# Usa el mismo mecanismo de rejilla que .cifras (separador de 1px en --linea
# sobre --panel) para que se vea como las tarjetas de las webs de los juegos.
EXTRA = """
header.top h1{margin:0;font-size:2.3rem;letter-spacing:.04em}
header.top h1 span{color:var(--rojo)}
.proyectos{display:grid;gap:1px;background:var(--linea);border:1px solid var(--linea);
  grid-template-columns:repeat(auto-fit,minmax(min(300px,100%),1fr))}
.proy{background:var(--panel);padding:1.4rem 1.3rem;display:flex;flex-direction:column}
.proy h3{margin:0 0 .35rem;font-size:1.15rem;color:var(--rojo)}
.proy h3 span{color:var(--suave);font-size:12px;letter-spacing:.08em}
.proy p.meta{margin:0 0 .9rem;font-size:11px;letter-spacing:.07em;
  text-transform:uppercase;color:var(--suave)}
.proy p.claim{margin:0 0 1rem;max-width:none;font-size:15px;color:var(--tinta)}
.proy p.datos{margin:0;padding-top:.85rem;border-top:1px solid var(--linea);
  font-size:13px;color:var(--suave)}
nav a.sec,a.entrar{border:1px solid var(--linea);padding:.4rem .95rem;
  color:var(--tinta);text-transform:uppercase;letter-spacing:.07em;font-size:13px;
  text-decoration:none}
nav a.sec:hover,nav a.sec:focus,a.entrar:hover,a.entrar:focus{border-color:var(--rojo)}
nav a.sec[aria-current]{background:var(--rojo);border-color:var(--rojo);color:var(--fondo)}
nav{align-items:center}
.resumen{margin:3rem 0}
.proy p.datos b{color:var(--oro);font-weight:400;font-variant-numeric:tabular-nums}
.proy p.enlaces{margin:auto 0 0;padding-top:1rem;font-size:12px;letter-spacing:.07em;
  text-transform:uppercase}
.proy p.enlaces a{margin-right:1.1rem}
.proy p.enlaces em{color:var(--suave);font-style:normal}
.parte{margin-top:3rem;scroll-margin-top:1rem}
.parte h3{margin:0 0 1rem;font-size:.95rem;letter-spacing:.1em;text-transform:uppercase;
  color:var(--oro)}
.parte h3 span{color:var(--suave);font-size:12px;letter-spacing:.08em;margin-left:.6rem}
"""


def mil(n, idioma):
    return f"{n:,}".replace(",", "." if idioma == "es" else ",")


def cif(n, idioma):
    """Un numero, con su separador de miles, para el pie de una tarjeta."""
    return f"<b>{mil(n, idioma)}</b>"


# --------------------------------------------------------------------------
# Los proyectos. Orden: por ano del juego y, dentro de 1984, por referencia de
# catalogo. Las cifras van copiadas de los README/docs de cada repositorio.
# --------------------------------------------------------------------------
DESENSAMBLADOS = [
    dict(
        clave="3dgolf",
        grupo="msx-exclusive",
        titulo="3D Golf Simulation",
        anio=1983,
        repo="https://github.com/antxiko/3DGolfSimulation-disassembly",
        web="https://antxiko.github.io/3DGolfSimulation-disassembly/",
        meta=dict(
            en="T&amp;E Soft &middot; MSX &middot; 16 KB cartridge",
            es="T&amp;E Soft &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="A cartridge <b>without a single Z80 instruction</b>: inside is "
               "a 246-line MSX-BASIC program the interpreter runs straight out "
               "of the ROM, and the boot trick is that the cartridge also "
               "carries <b>the interpreter&rsquo;s variable table from a real "
               "session</b>. The nine holes fit in <b>4,000 bytes</b> of "
               "coordinates, and the game has no terrain map: it asks the "
               "screen what colour the ground under the ball is painted.",
            es="Un cartucho <b>sin una sola instrucción Z80</b>: dentro hay un "
               "programa MSX-BASIC de 246 líneas que el intérprete ejecuta "
               "directamente desde la ROM, y el truco del arranque es que el "
               "cartucho lleva pegada <b>la tabla de variables de una partida "
               "de verdad</b>. Los nueve hoyos caben en <b>4.000 bytes</b> de "
               "coordenadas, y el juego no tiene mapa de terreno: le pregunta a "
               "la pantalla de qué color está pintado el suelo bajo la bola.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> "
                          f"unidentified &middot; <b>retokenises</b> byte for "
                          f"byte &middot; {cif(9041, i)} of BASIC program, "
                          f"{cif(4000, i)} of course &middot; {cif(246, i)} "
                          f"lines &middot; <b>100 %</b> of them commented"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin "
                          f"identificar &middot; <b>retokeniza</b> byte a byte "
                          f"&middot; {cif(9041, i)} de programa BASIC, "
                          f"{cif(4000, i)} de campo &middot; {cif(246, i)} "
                          f"líneas &middot; <b>100 %</b> comentadas"),
        ),
        nota=dict(
            en="the nine holes on its site are drawn from the ROM by running "
               "the program&rsquo;s own drawing subroutines in Python",
            es="los nueve hoyos de su web están dibujados desde la ROM "
               "ejecutando en Python las propias subrutinas de dibujo del "
               "programa",
        ),
    ),
    dict(
        clave="bomberman",
        grupo="msx-exclusive",
        titulo="Bomber Man",
        anio=1983,
        repo="https://github.com/antxiko/Bomberman-disassembly",
        web="https://antxiko.github.io/Bomberman-disassembly/",
        meta=dict(
            en="Hudson Soft &middot; MSX &middot; 8 KB cartridge",
            es="Hudson Soft &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="The smallest cartridge in this series, and the whole game fits "
               "inside it <b>without a single sprite</b>: the bomber, the "
               "monsters, the bombs and the flames are all name-table tiles. "
               "There is no map data structure either &mdash; the game reads "
               "the tile number, and three comparisons carry the lot. Its "
               "cartridge header <b>is code</b>: INIT points at 0x4004, where "
               "STATEMENT, DEVICE and TEXT should be.",
            es="El cartucho más pequeño de esta serie, y el juego entero cabe "
               "dentro <b>sin un solo sprite</b>: el bombero, los bichos, las "
               "bombas y las llamas son casillas de la tabla de nombres. "
               "Tampoco hay una estructura de datos del mapa &mdash;el juego "
               "lee el número de casilla, y tres comparaciones sostienen todo "
               "lo demás&mdash;. Su cabecera de cartucho <b>es código</b>: "
               "INIT apunta a 0x4004, donde deberían estar STATEMENT, DEVICE "
               "y TEXT.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(3557, i)} of code, {cif(4635, i)} of data "
                          f"&middot; {cif(200, i)} routines, none under 10% "
                          f"&middot; commented to <b>50.2%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(3557, i)} de código, {cif(4635, i)} de datos "
                          f"&middot; {cif(200, i)} rutinas, ninguna por debajo "
                          f"del 10 % &middot; comentado al <b>50,2 %</b>"),
        ),
        nota=dict(
            en="every fourth stage the game <b>drops the bombs for you</b> "
               "&mdash; and hides a different prize under the bricks, chosen "
               "by the very same mask",
            es="cada cuatro fases el juego <b>pone las bombas solo</b> &mdash;y "
               "esconde otro premio debajo de los ladrillos, elegido con la "
               "misma máscara&mdash;",
        ),
    ),
    dict(
        clave="timepilot",
        grupo="konami",
        titulo="Time Pilot",
        anio=1983,
        repo="https://github.com/antxiko/TimePilot-disassembly",
        web="https://antxiko.github.io/TimePilot-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-703",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-703",
        ),
        claim=dict(
            en="The plane does not move: it turns, one step at a time between "
               "sixteen directions, and only the drawing in use is in video "
               "memory. The shots and the end-of-era machine are not sprites "
               "but screen characters that read the cell before writing "
               "themselves into it. And the attract mode flies by reading the "
               "cartridge's own code.",
            es="El avión no se mueve: gira, un paso cada vez entre dieciséis "
               "direcciones, y en la memoria de vídeo solo está el dibujo que "
               "toca. Los disparos y el bicho del final de época no son "
               "sprites, son caracteres de la pantalla que leen la casilla "
               "antes de escribirse en ella. Y la demo vuela leyendo el propio "
               "código del cartucho.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(8911, i)} of code, {cif(7473, i)} of data "
                          f"&middot; {cif(593, i)} routines &middot; commented to "
                          f"<b>23.4%</b> &middot; measured in "
                          f"openMSX: the interrupt takes <b>50.1%</b> of the frame"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(8911, i)} de código, {cif(7473, i)} de datos "
                          f"&middot; {cif(593, i)} rutinas &middot; comentado al "
                          f"<b>23,4 %</b> &middot; medido en "
                          f"openMSX: la interrupción se come el <b>50,1 %</b> del "
                          f"cuadro"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="frogger",
        grupo="konami",
        titulo="Frogger",
        anio=1983,
        repo="https://github.com/antxiko/Frogger-disassembly",
        web="https://antxiko.github.io/Frogger-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 8 KB cartridge &middot; RC-704",
            es="Konami &middot; MSX &middot; cartucho de 8 KB &middot; RC-704",
        ),
        claim=dict(
            en="Half the size of any other Konami cartridge here, and it "
               "carries the very same sound player as Time Pilot: 163 bytes "
               "with only three different. Logs and cars do not spend a single "
               "sprite &mdash; four pre-generated versions of every drawing, "
               "shifted two pixels at a time &mdash; and the whole attract "
               "mode fits in fifteen bytes.",
            es="La mitad de grande que cualquier otro Konami de aquí, y lleva "
               "dentro el mismo reproductor de sonido que Time Pilot: 163 "
               "bytes con solo tres distintos. Los troncos y los coches no "
               "gastan un solo sprite &mdash;cuatro versiones pregeneradas de "
               "cada dibujo, de dos en dos píxeles&mdash; y la demo entera "
               "cabe en quince bytes.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(4880, i)} of code, {cif(3312, i)} of data "
                          f"&middot; {cif(314, i)} routines &middot; commented to <b>25.6%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(4880, i)} de código, {cif(3312, i)} de datos "
                          f"&middot; {cif(314, i)} rutinas &middot; comentado al <b>25,6 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="supercobra",
        grupo="konami",
        titulo="Super Cobra",
        anio=1983,
        repo="https://github.com/antxiko/SuperCobra-disassembly",
        web="https://antxiko.github.io/SuperCobra-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 8 KB cartridge &middot; RC-705",
            es="Konami &middot; MSX &middot; cartucho de 8 KB &middot; RC-705",
        ),
        claim=dict(
            en="The main thread does nothing: it hooks the interrupt and "
               "settles into a <code>jr $</code> forever, so the whole game "
               "runs inside the video hook. It shares 400 bytes with Athletic "
               "Land and <b>not one run of bytes with Frogger</b>, from the "
               "same year and the same 8 KB. And the letters are not even in "
               "the cartridge: they are copied from the BASIC ROM.",
            es="El hilo principal no hace nada: engancha la interrupción y se "
               "queda en un <code>jr $</code> para siempre, así que el juego "
               "entero corre dentro del gancho de vídeo. Comparte 400 bytes "
               "con Athletic Land y <b>ni un byte seguido con Frogger</b>, del "
               "mismo año y de los mismos 8 KB. Y las letras ni siquiera están "
               "en el cartucho: se copian de la ROM del BASIC.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5783, i)} of code, {cif(2409, i)} of data "
                          f"&middot; {cif(407, i)} routines &middot; commented "
                          f"to <b>24.2%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5783, i)} de código, {cif(2409, i)} de datos "
                          f"&middot; {cif(407, i)} rutinas &middot; comentado "
                          f"al <b>24,2 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="athletic",
        grupo="konami",
        titulo="Athletic Land",
        anio=1984,
        repo="https://github.com/antxiko/AthleticLand-disassembly",
        web="https://antxiko.github.io/AthleticLand-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-700",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-700",
        ),
        claim=dict(
            en="Konami's first MSX cartridge. The game is a table of thirty-two "
               "screens, not a map, and what kills you is not the height you fall "
               "to but the height you fell from. The vine is nine drawings, each "
               "ending with the three bytes that say where its tip is.",
            es="El primer cartucho de Konami para MSX. El juego es una tabla de "
               "treinta y dos pantallas, no un mapa, y lo que te mata no es la "
               "altura a la que caes, sino la altura desde la que caíste. La liana "
               "son nueve dibujos, cada uno con tres bytes al final que dicen "
               "dónde está su punta.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(7448, i)} of code, {cif(8936, i)} of data "
                          f"&middot; {cif(513, i)} routines &middot; commented to <b>29.7%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(7448, i)} de código, {cif(8936, i)} de datos "
                          f"&middot; {cif(513, i)} rutinas &middot; comentado al <b>29,7 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="antarctic",
        grupo="konami",
        titulo="Antarctic Adventure",
        anio=1984,
        repo="https://github.com/antxiko/AntarcticAdventure-disassembly",
        web="https://antxiko.github.io/AntarcticAdventure-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-701",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-701",
        ),
        claim=dict(
            en="Three different builds of this cartridge are taken apart here, "
               "each in its own folder, and all three reassemble byte for byte. "
               "The attract mode is a recording: 64 bytes carrying the joystick's "
               "own bits, read one every 32 frames. And NEW ZEALAND is spelled out "
               "inside for a research base nobody visits.",
            es="Aquí se desmontan tres compilaciones distintas del cartucho, cada "
               "una en su carpeta, y las tres reensamblan byte a byte. La "
               "demostración va grabada: 64 bytes con los bits del propio joystick, "
               "leídos uno cada 32 fotogramas. Y NEW ZEALAND está escrito dentro "
               "para una base a la que no se llega nunca.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; <b>three builds</b>, all <b>byte for byte</b> "
                          f"&middot; main listing: {cif(5947, i)} of code, "
                          f"{cif(10437, i)} of data &middot; commented to <b>24.0%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; <b>tres compilaciones</b>, las tres <b>byte a "
                          f"byte</b> &middot; listado principal: {cif(5947, i)} de "
                          f"código, {cif(10437, i)} de datos &middot; comentado al "
                          f"<b>24,0 %</b>"),
        ),
        nota=dict(
            en="which build is which is not settled",
            es="cuál es cuál no está cerrado",
        ),
    ),
    dict(
        clave="monkey",
        grupo="konami",
        titulo="Monkey Academy",
        anio=1984,
        repo="https://github.com/antxiko/MonkeyAcademy-disassembly",
        web="https://antxiko.github.io/MonkeyAcademy-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-702",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-702",
        ),
        claim=dict(
            en="Konami's arithmetic cartridge. The five levels are five scripts "
               "of three to five bytes, the digit that gets hidden depends on "
               "the one you can see, and the fruit gets thrown back and forth "
               "between the monkey and the crabs.",
            es="El cartucho de aritmética de Konami. Los cinco niveles son cinco "
               "guiones de tres a cinco bytes, la cifra que se tapa depende de "
               "la que se ve, y las frutas se las tiran unos a otros el mono y "
               "los cangrejos.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(8962, i)} of code, {cif(7422, i)} of data "
                          f"&middot; {cif(498, i)} routines &middot; commented to <b>25.9%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(8962, i)} de código, {cif(7422, i)} de datos "
                          f"&middot; {cif(498, i)} rutinas &middot; comentado al <b>25,9 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="billiards",
        grupo="konami",
        titulo="Konami&rsquo;s Billiards",
        anio=1984,
        repo="https://github.com/antxiko/KonamisBilliards-disassembly",
        web="https://antxiko.github.io/KonamisBilliards-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-706",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-706",
        ),
        claim=dict(
            en="Collision physics in the eight kilobytes the game uses: trigonometry by slope, "
               "a twelve-byte square root that <b>rounds</b>, and 45&deg; "
               "bounces done by swapping the two velocity components, without "
               "one multiplication. There are only <b>seven balls</b> — the "
               "eighth entry is the point you aim at — and the attract mode "
               "plays by <b>writing the fire button</b> into the same "
               "variables where the player&rsquo;s keys land.",
            es="Una física de choques en los ocho kilobytes que ocupa el juego: trigonometría por "
               "pendiente, una raíz cuadrada de doce bytes que <b>redondea</b>, "
               "y rebotes a 45&deg; resueltos intercambiando las dos "
               "componentes de la velocidad, sin una sola multiplicación. Solo "
               "hay <b>siete bolas</b> —la octava entrada es el punto al que "
               "se apunta— y el attract juega <b>escribiendo el botón de "
               "tiro</b> en las mismas variables donde caen las teclas del "
               "jugador.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5343, i)} of code, {cif(11041, i)} of data "
                          f"&middot; {cif(333, i)} routines &middot; commented "
                          f"to <b>39.3%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5343, i)} de código, {cif(11041, i)} de datos "
                          f"&middot; {cif(333, i)} rutinas &middot; comentado "
                          f"al <b>39,3 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="mahjong",
        grupo="konami",
        titulo="Konami&rsquo;s Mahjong Dojo",
        anio=1984,
        repo="https://github.com/antxiko/KonamisMahjongDojo-disassembly",
        web="https://antxiko.github.io/KonamisMahjongDojo-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 32 KB cartridge &middot; RC-707",
            es="Konami &middot; MSX &middot; cartucho de 32 KB &middot; RC-707",
        ),
        claim=dict(
            en="The whole game runs <b>inside the interrupt</b> &mdash; the deal, the "
               "scoring, the screens &mdash; while the main program is an "
               "<code>ei / jr $</code> that never gets the machine back. And the "
               "computer <b>does not play mahjong</b>: its thirteen tiles are "
               "written into the cartridge one away from completion, and the tile "
               "it throws is <b>drawn from the wall</b> and then filtered so it "
               "looks like a human discard. Even the empty slot in its face-down "
               "hand is theatre.",
            es="El juego entero corre <b>dentro de la interrupción</b> &mdash;el reparto, "
               "el recuento, las pantallas&mdash; mientras el programa principal es "
               "un <code>ei / jr $</code> que no recupera el control nunca. Y el "
               "ordenador <b>no juega al mahjong</b>: sus trece fichas están "
               "escritas en el cartucho a una de completarse, y la que suelta la "
               "<b>sortea del muro</b> y luego la filtra para que parezca un "
               "descarte humano. Hasta el hueco vacío de su mano boca abajo es "
               "teatro.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(15432, i)} of code, {cif(17336, i)} of data "
                          f"&middot; {cif(1001, i)} routines &middot; commented "
                          f"to <b>30.7%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(15432, i)} de código, {cif(17336, i)} de datos "
                          f"&middot; {cif(1001, i)} rutinas &middot; comentado "
                          f"al <b>30,7 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="hyperolympic1",
        grupo="konami",
        titulo="Hyper Olympic 1",
        anio=1984,
        repo="https://github.com/antxiko/HyperOlympic1-disassembly",
        web="https://antxiko.github.io/HyperOlympic1-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-710",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-710",
        ),
        claim=dict(
            en="Almost nothing here is drawn: the screens are scripts that get "
               "interpreted, and the large letters are manufactured by "
               "stretching the small ones. The 400 metres does not exist in the "
               "arcade &mdash; it is the 100 metres label with <b>one glyph "
               "changed</b>. And the stopwatch was worked out for 60 Hz, so in "
               "Europe a &laquo;12.00&raquo; is really 14.4 seconds.",
            es="Aquí casi nada está dibujado: las pantallas son guiones que se "
               "interpretan, y las letras grandes se fabrican estirando las "
               "pequeñas. Los 400 metros no existen en el arcade &mdash;son el "
               "rótulo de los 100 con <b>un glifo cambiado</b>&mdash;. Y el "
               "cronómetro está calculado para 60 Hz, así que en Europa un "
               "&laquo;12,00&raquo; son 14,4 segundos de verdad.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(9335, i)} of code, {cif(7049, i)} of data "
                          f"&middot; {cif(569, i)} routines &middot; commented "
                          f"to <b>33.4%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(9335, i)} de código, {cif(7049, i)} de datos "
                          f"&middot; {cif(569, i)} rutinas &middot; comentado "
                          f"al <b>33,4 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="hyperolympic2",
        grupo="konami",
        titulo="Hyper Olympic 2",
        anio=1984,
        repo="https://github.com/antxiko/HyperOlympic2-disassembly",
        web="https://antxiko.github.io/HyperOlympic2-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-711",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-711",
        ),
        claim=dict(
            en="Four new events on the previous cartridge&rsquo;s program: "
               "<b>83.4 % of its instructions are here</b>, and the motor that "
               "span the hammer over there is the one that lifts the high "
               "jumper. What belongs to this one fits in 1,519 bytes &mdash; "
               "and in the first event&rsquo;s label, which reads <b>110 "
               "HURDLERS</b>, with the typo written into the ROM.",
            es="Cuatro pruebas nuevas sobre el programa del cartucho anterior: "
               "<b>el 83,4 % de sus instrucciones están aquí</b>, y el motor "
               "que allí hacía girar el martillo es el que aquí levanta al "
               "saltador de altura. Lo propio de éste cabe en 1.519 bytes "
               "&mdash;y en el rótulo de la primera prueba, que dice <b>110 "
               "HURDLERS</b>, con la errata escrita en la ROM.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(9872, i)} of code, {cif(6512, i)} of data "
                          f"&middot; {cif(647, i)} routines &middot; commented "
                          f"to <b>29.9%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(9872, i)} de código, {cif(6512, i)} de datos "
                          f"&middot; {cif(647, i)} rutinas &middot; comentado "
                          f"al <b>29,9 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="holeinone",
        grupo="msx-exclusive",
        titulo="Hole in One",
        anio=1984,
        repo="https://github.com/antxiko/HoleInOne-disassembly",
        web="https://antxiko.github.io/HoleInOne-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 16 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="An eighteen-hole course, par 72 and 6,430 metres, in 16 KB: a "
               "hole fits in three hundred bytes because <b>its header is its "
               "palette</b> &mdash; the table starts three bytes early so the "
               "opcode&rsquo;s own nibble lands on it. The cartridge builds "
               "<b>three trigonometry tables in RAM</b> at boot, and the "
               "wordmark loads by <b>calling into the middle of an "
               "instruction</b>, where the operand runs as <code>xor a</code>.",
            es="Un campo de dieciocho hoyos, par 72 y 6.430 metros, en 16 KB: "
               "un hoyo cabe en trescientos bytes porque <b>su cabecera es su "
               "paleta</b> &mdash;la tabla empieza tres bytes antes para que el "
               "nibble del propio opcode caiga encima&mdash;. El cartucho monta "
               "<b>tres tablas de trigonometria en RAM</b> al arrancar, y el "
               "rotulo se carga <b>llamando a mitad de una instruccion</b>, "
               "donde el operando se ejecuta como <code>xor a</code>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(6065, i)} of code, {cif(10319, i)} of data "
                          f"&middot; {cif(358, i)} routines &middot; commented "
                          f"to <b>42.0%</b>, none below 10%"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(6065, i)} de codigo, {cif(10319, i)} de datos "
                          f"&middot; {cif(358, i)} rutinas &middot; comentado al "
                          f"<b>42,0 %</b>, ninguna por debajo del 10 %"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="dunkshot",
        grupo="msx-exclusive",
        titulo="Dunk Shot",
        anio=1986,
        repo="https://github.com/antxiko/DunkShot-disassembly",
        web="https://antxiko.github.io/DunkShot-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 32 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en="Three-on-three basketball on a <b>56-column court seen through "
               "a 32-column window</b>, with no hardware scrolling. Every player "
               "is <b>four sprites</b> (hair, skin, shirt, skin) and the flicker "
               "is deliberate: seven groups sorted by depth, shown forwards and "
               "reversed on alternate frames. The computer teams are <b>generated by "
               "level</b>, teams are saved to tape as a BSAVE, and the whole "
               "court, the 160 poses and six screens are drawn from the ROM and "
               "checked against openMSX down to zero bytes.",
            es="Baloncesto de tres contra tres en una <b>pista de 56 columnas "
               "vista por una ventana de 32</b>, sin scroll por hardware. Cada "
               "jugador son <b>cuatro sprites</b> (pelo, piel, camiseta, piel) y "
               "el parpadeo est&aacute; programado: siete grupos ordenados por "
               "profundidad, del derecho y del rev&eacute;s en cuadros alternos. Los equipos de la "
               "m&aacute;quina se <b>fabrican por nivel</b>, los equipos se "
               "graban en cinta como un BSAVE, y la pista entera, las 160 poses "
               "y seis pantallas est&aacute;n dibujadas desde la ROM y "
               "cotejadas contra openMSX a cero bytes.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(20642, i)} of code, {cif(12126, i)} of data "
                          f"&middot; {cif(1289, i)} routines &middot; commented "
                          f"to <b>43.2%</b>, none below 10%"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(20642, i)} de c&oacute;digo, {cif(12126, i)} de datos "
                          f"&middot; {cif(1289, i)} rutinas &middot; comentado al "
                          f"<b>43,2 %</b>, ninguna por debajo del 10 %"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="holeinonepro",
        grupo="msx-exclusive",
        titulo="Hole in One Professional",
        anio=1986,
        repo="https://github.com/antxiko/HoleInOnePro-disassembly",
        web="https://antxiko.github.io/HoleInOnePro-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 32 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en="Two eighteen-hole courses, <b>thirty-five real tour "
               "professionals</b> and a full course editor, in 32 KB. The "
               "opponent does not compute its shot: it <b>rehearses it with "
               "the real physics</b> and retries until it likes the result. "
               "The terrain is decided <b>by the pixel</b>, read straight out "
               "of the VRAM. And what the editor saves is the <b>1984 "
               "cartridge&rsquo;s own file</b>, byte for byte.",
            es="Dos campos de dieciocho hoyos, <b>treinta y cinco "
               "profesionales reales</b> y un editor de campos completo, en "
               "32 KB. El rival no calcula el golpe: lo <b>ensaya con la "
               "fisica de verdad</b> y lo repite hasta que le sale. El terreno "
               "se decide <b>por el pixel</b>, leido de la propia VRAM. Y lo "
               "que graba el editor es el <b>fichero del cartucho de 1984</b>, "
               "byte a byte.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(14186, i)} of code, {cif(18582, i)} of data "
                          f"&middot; {cif(903, i)} routines &middot; commented "
                          f"to <b>44.4%</b>, none below 10%"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(14186, i)} de codigo, {cif(18582, i)} de datos "
                          f"&middot; {cif(903, i)} rutinas &middot; comentado al "
                          f"<b>44,4 %</b>, ninguna por debajo del 10 %"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="casioworldopen",
        grupo="casio",
        titulo="Casio World Open",
        anio=1985,
        repo="https://github.com/antxiko/CasioWorldOpen-disassembly",
        web="https://antxiko.github.io/CasioWorldOpen-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 32 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en="Eighteen holes stored as <b>ten layouts</b>: eight of them are "
               "used twice, once mirrored, and the flag is bit 7 of the same "
               "byte whose low nibble is the par. What look like sprites are "
               "not &mdash; the VDP only ever holds ten, five of them the ball "
               "at five sizes; everything else is tile indices, decompressed, "
               "spread apart and then <b>running-summed in 16 bits</b>.",
            es="Dieciocho hoyos guardados como <b>diez trazados</b>: ocho se "
               "usan dos veces, uno de ellos espejado, y la marca es el bit 7 "
               "del mismo byte cuyo nibble bajo es el par. Lo que parecen "
               "sprites no lo son &mdash;del VDP solo hay diez, y cinco son la "
               "bola a cinco tamanos&mdash;: todo lo demas son indices de tile, "
               "descomprimidos, separados y luego <b>sumados en cadena a 16 "
               "bits</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(8185, i)} of code, {cif(24583, i)} of data "
                          f"&middot; {cif(435, i)} routines &middot; commented "
                          f"to <b>37.0%</b>, none below 10%"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(8185, i)} de codigo, {cif(24583, i)} de datos "
                          f"&middot; {cif(435, i)} rutinas &middot; comentado al "
                          f"<b>37,0 %</b>, ninguna por debajo del 10 %"),
        ),
        nota=dict(
            en="its title screen is drawn without its text, and that is not a "
               "bug: the text comes from the machine's own font",
            es="su pantalla de titulo sale sin el texto, y no es un fallo: el "
               "texto lo pone la fuente de la propia maquina",
        ),
    ),
    dict(
        clave="circus",
        grupo="konami",
        titulo="Circus Charlie",
        anio=1984,
        repo="https://github.com/antxiko/CircusCharlie-disassembly",
        web="https://antxiko.github.io/CircusCharlie-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-712",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-712",
        ),
        claim=dict(
            en="<b>The whole game lives inside the interrupt</b>: INIT hooks "
               "H.KEYI and sits forever on a <code>jr $</code>. Five circus "
               "acts chosen by <b>a single byte</b>, and the ring drawn "
               "<b>from the cartridge's tables</b>, frame by frame, without "
               "one byte differing from the emulator.",
            es="<b>El juego entero vive en la interrupción</b>: INIT engancha "
               "H.KEYI y se queda para siempre en un <code>jr $</code>. Cinco "
               "números de circo repartidos por <b>un solo byte</b>, y la pista "
               "dibujada <b>desde las tablas del cartucho</b>, cuadro a "
               "cuadro, sin un byte distinto del emulador.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(7894, i)} of code, {cif(8490, i)} of data "
                          f"&middot; {cif(576, i)} routines &middot; commented "
                          f"to <b>47.1%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(7894, i)} de código, {cif(8490, i)} de datos "
                          f"&middot; {cif(576, i)} rutinas &middot; comentado "
                          f"al <b>47,1 %</b>"),
        ),
        nota=dict(
            en="The <b>five acts</b> drawn from the cartridge's tables, with "
               "Charlie and the obstacles: <b>0 bytes</b> different from "
               "openMSX.",
            es="Los <b>cinco números</b> dibujados desde las tablas del "
               "cartucho, con Charlie y los obstáculos: <b>0 bytes</b> "
               "distintos de openMSX.",
        ),
    ),
    dict(
        clave="magicaltree",
        grupo="konami",
        titulo="Magical Tree",
        anio=1984,
        repo="https://github.com/antxiko/MagicalTree-disassembly",
        web="https://antxiko.github.io/MagicalTree-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-713",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-713",
        ),
        claim=dict(
            en="<b>The level lives in VRAM</b>: each stage's script goes up to "
               "<code>0x3B80</code>, behind the sprite attributes, and the "
               "screen doubles as the map. <b>Nine stages</b> drawn from the "
               "cartridge's tables without one cell differing from the "
               "emulator.",
            es="<b>El nivel vive en la VRAM</b>: el guion de cada fase sube a "
               "<code>0x3B80</code>, detrás de los atributos de los sprites, y "
               "la pantalla hace de mapa. <b>Nueve fases</b> dibujadas desde "
               "las tablas del cartucho sin una celda distinta del emulador.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(8537, i)} of code, {cif(7847, i)} of data "
                          f"&middot; {cif(628, i)} routines &middot; commented "
                          f"to <b>47.4%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(8537, i)} de código, {cif(7847, i)} de datos "
                          f"&middot; {cif(628, i)} rutinas &middot; comentado "
                          f"al <b>47,4 %</b>"),
        ),
        nota=dict(
            en="The tree's <b>nine stages</b>, whole, drawn from each stage's "
               "script: <b>0 cells</b> different from openMSX in 156 dumps.",
            es="Las <b>nueve fases</b> del árbol, enteras, dibujadas desde el "
               "guion de cada fase: <b>0 celdas</b> distintas de openMSX en 156 "
               "volcados.",
        ),
    ),
    dict(
        clave="comicbakery",
        grupo="konami",
        titulo="Comic Bakery",
        anio=1984,
        repo="https://github.com/antxiko/ComicBakery-disassembly",
        web="https://antxiko.github.io/ComicBakery-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-714",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-714",
        ),
        claim=dict(
            en="<b>A 92-column bakery</b> whose machines change from one "
               "stage to the next, an <b>eight-minute working day</b>, and "
               "the raccoons the listing called carts, <b>drawn from the "
               "ROM</b> without one byte differing from the emulator.",
            es="<b>Una panadería de 92 columnas</b> que cambia de máquinas de "
               "una fase a otra, una <b>jornada de ocho minutos</b>, y los "
               "mapaches que el listado llamaba carros, <b>dibujados desde la "
               "ROM</b> sin un byte distinto del emulador.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(8097, i)} of code, {cif(8287, i)} of data "
                          f"&middot; {cif(535, i)} routines &middot; commented "
                          f"to <b>46.9%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(8097, i)} de código, {cif(8287, i)} de datos "
                          f"&middot; {cif(535, i)} rutinas &middot; comentado "
                          f"al <b>46,9 %</b>"),
        ),
        nota=dict(
            en="The <b>baker</b>'s fourteen poses, the <b>three "
               "raccoons</b> and the <b>bakery of each stage</b>, drawn from "
               "the ROM: <b>0 bytes</b> different from openMSX in 16 dumps.",
            es="El <b>panadero</b> en sus catorce poses, los <b>tres "
               "mapaches</b> y la <b>panadería de cada fase</b>, dibujados "
               "desde la ROM: <b>0 bytes</b> distintos de openMSX en 16 "
               "volcados.",
        ),
    ),
    dict(
        clave="hyperrally",
        grupo="konami",
        titulo="Hyper Rally",
        anio=1985,
        repo="https://github.com/antxiko/HyperRally-disassembly",
        web="https://antxiko.github.io/HyperRally-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-718",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-718",
        ),
        claim=dict(
            en="The road is pseudo-3D with no 3D: each strip is picked from a "
               "table of shapes indexed by the curve ahead. And hidden at the "
               "tail of the ROM, in katakana, is Konami&rsquo;s house mark "
               "&mdash; <b>RC-718</b> &mdash; the signature Manuel Pazos found.",
            es="La carretera es pseudo-3D sin 3D: cada franja se saca de una "
               "tabla de formas indexada por la curva que viene. Y escondida al "
               "final de la ROM, en katakana, está la marca de la casa de Konami "
               "&mdash; <b>RC-718</b> &mdash;, la firma que encontró Manuel Pazos.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(6446, i)} of code, {cif(9938, i)} of data "
                          f"&middot; {cif(428, i)} routines &middot; commented "
                          f"to <b>22.8%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(6446, i)} de código, {cif(9938, i)} de datos "
                          f"&middot; {cif(428, i)} rutinas &middot; comentado "
                          f"al <b>22,8 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="skyjaguar",
        grupo="konami",
        titulo="Sky Jaguar",
        anio=1984,
        repo="https://github.com/antxiko/SkyJaguar-disassembly",
        web="https://antxiko.github.io/SkyJaguar-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-721",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-721",
        ),
        claim=dict(
            en="There are no levels: one <b>1,920-row</b> stage that repeats. "
               "And the fine scroll is not computed but <b>stored</b> &mdash; "
               "every landscape strip is kept in eight versions, the same one "
               "started zero to seven rows lower. The giant enemy has no body "
               "sprites either: the background draws it.",
            es="No hay niveles: una sola fase de <b>1.920 filas</b> que se "
               "repite. Y el desplazamiento fino no se calcula, está "
               "<b>guardado</b> &mdash; cada tira del paisaje se guarda en ocho "
               "versiones, la misma empezada de cero a siete filas más abajo. Al "
               "enemigo gigante tampoco le dibujan sprites el cuerpo: se lo "
               "pinta el fondo.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(7086, i)} of code, {cif(9298, i)} of data "
                          f"&middot; {cif(461, i)} routines &middot; commented "
                          f"to <b>32.1%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(7086, i)} de código, {cif(9298, i)} de datos "
                          f"&middot; {cif(461, i)} rutinas &middot; comentado "
                          f"al <b>32,1 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="golf",
        grupo="konami",
        titulo="Konami's Golf",
        anio=1985,
        repo="https://github.com/antxiko/KonamisGolf-disassembly",
        web="https://antxiko.github.io/KonamisGolf-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-723",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-723",
        ),
        claim=dict(
            en="Nine holes in 16 KB, and every one of them stored <b>once</b>: "
               "the same bytes are read as a VRAM script to paint the plan view "
               "and as data to build the grid that knows fairway from bunker. "
               "The wind is rolled from <b>the memory refresh register</b>, and "
               "the ball&rsquo;s height is never stored anywhere &mdash; it is "
               "the gap between its two sprites.",
            es="Nueve hoyos en 16 KB, y cada uno guardado <b>una sola vez</b>: "
               "los mismos bytes se leen como guion de VRAM para pintar el plano "
               "y como datos para armar la rejilla que sabe dónde está la calle "
               "y dónde el búnker. El viento se sortea con <b>el registro de "
               "refresco de la memoria</b>, y la altura de la bola no se guarda "
               "en ninguna parte &mdash; es la distancia entre sus dos sprites.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(8665, i)} of code, {cif(7719, i)} of data "
                          f"&middot; {cif(558, i)} routines &middot; commented "
                          f"to <b>35.4%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(8665, i)} de código, {cif(7719, i)} de datos "
                          f"&middot; {cif(558, i)} rutinas &middot; comentado "
                          f"al <b>35,4 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="mopiranger",
        grupo="konami",
        titulo="Mopi Ranger",
        anio=1985,
        repo="https://github.com/antxiko/MopiRanger-disassembly",
        web="https://antxiko.github.io/MopiRanger-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-728",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-728",
        ),
        claim=dict(
            en="The house&rsquo;s secret bonus &mdash;<b>5730 points</b>, which "
               "read <i>go-na-mi</i> in Japanese&mdash;, an attract mode that "
               "is not AI but a <b>recorded game of 77 keypresses</b>, and a "
               "game that keeps <b>no collision map</b>: it reads the screen "
               "to find out where you can walk.",
            es="El premio secreto de la casa &mdash;<b>5730 puntos</b>, que en "
               "japonés se leen <i>go-na-mi</i>&mdash;, una demostración que "
               "no es inteligencia sino una <b>partida grabada de 77 "
               "pulsaciones</b>, y un juego que <b>no guarda mapa de "
               "colisiones</b>: lee la pantalla para saber por dónde se puede "
               "pasar.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(7789, i)} of code, {cif(8595, i)} of data "
                          f"&middot; {cif(512, i)} routines &middot; commented "
                          f"to <b>53.0%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(7789, i)} de código, {cif(8595, i)} de datos "
                          f"&middot; {cif(512, i)} rutinas &middot; comentado "
                          f"al <b>53,0 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="roadfighter",
        grupo="konami",
        titulo="Road Fighter",
        anio=1985,
        repo="https://github.com/antxiko/RoadFighter-disassembly",
        web="https://antxiko.github.io/RoadFighter-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-730",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-730",
        ),
        claim=dict(
            en="A game that stores <b>nowhere</b> where the road is &mdash;it "
               "reads it off the screen&mdash;, a routine <b>hidden inside "
               "its own pointer table</b>, and two builds that differ by a "
               "<b>single byte</b>.",
            es="Un juego que <b>no guarda</b> por dónde va la carretera "
               "&mdash;la lee de la pantalla&mdash;, una rutina <b>escondida "
               "dentro de su propia tabla de punteros</b>, y dos "
               "compilaciones que se diferencian en <b>un solo byte</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(7797, i)} of code, {cif(8587, i)} of data "
                          f"&middot; {cif(482, i)} routines &middot; commented "
                          f"to <b>55.1%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(7797, i)} de código, {cif(8587, i)} de datos "
                          f"&middot; {cif(482, i)} rutinas &middot; comentado "
                          f"al <b>55,1 %</b>"),
        ),
        nota=dict(
            en=None,
            es=None,
        ),
    ),
    dict(
        clave="pingpong",
        grupo="konami",
        titulo="Konami's Ping Pong",
        anio=1985,
        repo="https://github.com/antxiko/KonamisPingPong-disassembly",
        web="https://antxiko.github.io/KonamisPingPong-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-731",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-731",
        ),
        claim=dict(
            en="A table whose right half is <b>not stored anywhere</b> "
               "&mdash;it is drawn by mirroring the left one byte by "
               "byte&mdash;, forty frames each carrying <b>the pointer to its "
               "own patterns</b> right behind it, and the whole of table "
               "tennis scoring written <b>in BCD</b>.",
            es="Una mesa cuya mitad derecha <b>no está guardada</b> &mdash;se "
               "dibuja reflejando la izquierda byte a byte&mdash;, cuarenta "
               "fotogramas que llevan pegado detrás <b>el puntero a sus "
               "propios patrones</b>, y el reglamento del tenis de mesa "
               "entero escrito <b>en BCD</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(7676, i)} of code, {cif(8708, i)} of data "
                          f"&middot; {cif(548, i)} routines &middot; commented "
                          f"to <b>64.3%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(7676, i)} de código, {cif(8708, i)} de datos "
                          f"&middot; {cif(548, i)} rutinas &middot; comentado "
                          f"al <b>64,3 %</b>"),
        ),
        nota=dict(
            en="The densest listing in the series.",
            es="El listado más denso de la serie.",
        ),
    ),
    dict(
        clave="soccer",
        grupo="konami",
        titulo="Konami&rsquo;s Soccer",
        anio=1985,
        repo="https://github.com/antxiko/KonamisSoccer-disassembly",
        web="https://antxiko.github.io/KonamisSoccer-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 32 KB cartridge &middot; RC-732",
            es="Konami &middot; MSX &middot; cartucho de 32 KB &middot; RC-732",
        ),
        claim=dict(
            en="A 1985 football game that <b>calls offside</b> &mdash;and only "
               "from level 3 up against the machine&mdash;, twelve players "
               "that are <b>not sprites but 3x3 tile patches</b> over an "
               "eighty-column pitch held in RAM, and an aim that is never "
               "computed: it is <b>looked up in two tables</b>.",
            es="Un fútbol de 1985 que <b>pita el fuera de juego</b> &mdash;y "
               "sólo del nivel 3 en adelante contra la máquina&mdash;, doce "
               "jugadores que <b>no son sprites sino parches de 3x3 "
               "casillas</b> sobre un campo de ochenta columnas guardado en la "
               "RAM, y una puntería que no se calcula: <b>se consulta en dos "
               "tablas</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(20116, i)} of code, {cif(12652, i)} of data "
                          f"&middot; {cif(1213, i)} routines &middot; commented "
                          f"to <b>36.5%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(20116, i)} de código, {cif(12652, i)} de datos "
                          f"&middot; {cif(1213, i)} rutinas &middot; comentado "
                          f"al <b>36,5 %</b>"),
        ),
        nota=dict(
            en="The same cartridge also came out as <b>Konami&rsquo;s "
               "Football</b>: <b>one instruction out of 9,755</b> differs.",
            es="El mismo cartucho salió también como <b>Konami&rsquo;s "
               "Football</b>: cambia <b>una instrucción de 9.755</b>.",
        ),
    ),
    dict(
        clave="kingsvalley",
        grupo="konami",
        titulo="King's Valley",
        anio=1985,
        repo="https://github.com/antxiko/KingsValley-disassembly",
        web="https://antxiko.github.io/KingsValley-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-727",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-727",
        ),
        claim=dict(
            en="The colour table kept <b>underneath</b> the pattern table, "
               "the explorer&rsquo;s position in <b>twenty-four bits</b>, and "
               "<b>eighty-seven bytes of code</b> hidden behind a "
               "<code>push</code>. Sprite flicker is shared out on purpose, "
               "and the stone changes colour every four rooms.",
            es="La tabla de colores <b>debajo</b> de la de patrones, la "
               "posición del explorador en <b>veinticuatro bits</b>, y "
               "<b>ochenta y siete bytes de código</b> escondidos detrás de "
               "un <code>push</code>. El parpadeo de los sprites está "
               "repartido a propósito, y la piedra cambia de color cada "
               "cuatro salas.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(9803, i)} of code, {cif(6581, i)} of data "
                          f"&middot; {cif(651, i)} routines &middot; commented "
                          f"to <b>45.5%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(9803, i)} de código, {cif(6581, i)} de datos "
                          f"&middot; {cif(651, i)} rutinas &middot; comentado "
                          f"al <b>45,5 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="baseball",
        grupo="konami",
        titulo="Konami's Baseball",
        anio=1984,
        repo="https://github.com/antxiko/KonamisBaseball-disassembly",
        web="https://antxiko.github.io/KonamisBaseball-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-724",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-724",
        ),
        claim=dict(
            en="The script&rsquo;s address written <b>behind the CALL "
               "itself</b>, the <b>twelve teams</b> of the 1984 Japanese "
               "league hidden in twelve letters, and a computer opponent that "
               "plays by <b>writing into the joystick slot</b>. The menu demo "
               "plays itself, and it is silent on purpose.",
            es="La dirección del guion escrita <b>detrás del propio CALL</b>, "
               "los <b>doce equipos</b> de la liga japonesa de 1984 "
               "escondidos en doce letras, y una máquina que juega "
               "<b>escribiendo en el hueco del mando</b>. La demostración del "
               "menú se juega sola, y es muda a propósito.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(9618, i)} of code, {cif(6766, i)} of data "
                          f"&middot; {cif(629, i)} routines &middot; commented "
                          f"to <b>44.5%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(9618, i)} de código, {cif(6766, i)} de datos "
                          f"&middot; {cif(629, i)} rutinas &middot; comentado "
                          f"al <b>44,5 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="knightmare",
        grupo="konami",
        titulo="Knightmare",
        anio=1986,
        repo="https://github.com/antxiko/Knightmare-disassembly",
        web="https://antxiko.github.io/Knightmare-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 32 KB cartridge &middot; RC-739",
            es="Konami &middot; MSX &middot; cartucho de 32 KB &middot; RC-739",
        ),
        claim=dict(
            en="<b>Konami left two typos in its cosine tables.</b> A cosine "
               "quadrant can only go down; these two go up once each, and the "
               "value that goes up is <b>precisely the only one</b> that "
               "departs from the function. Inside there is also a cheat that "
               "asks for <b>left and right at once</b> &mdash; impossible on a "
               "joystick &mdash; and hands over twenty-six lives.",
            es="<b>Konami dejó dos erratas en sus tablas de coseno.</b> Un "
               "cuadrante de coseno solo puede bajar; estos dos suben una vez "
               "cada uno, y el valor que sube es <b>justo el único</b> que se "
               "aparta de la función. Dentro hay además un truco que pide "
               "<b>izquierda y derecha a la vez</b> &mdash;imposible en un "
               "joystick&mdash; y regala veintiséis vidas.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(15233, i)} of code, {cif(17535, i)} of data "
                          f"&middot; {cif(985, i)} routines &middot; commented "
                          f"to <b>22.4%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(15233, i)} de código, {cif(17535, i)} de datos "
                          f"&middot; {cif(985, i)} rutinas &middot; comentado "
                          f"al <b>22,4 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="penguinadventure",
        grupo="konami",
        titulo="Penguin Adventure",
        anio=1986,
        repo="https://github.com/antxiko/PenguinAdventure-disassembly",
        web="https://antxiko.github.io/PenguinAdventure-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 128 KB cartridge &middot; RC-743",
            es="Konami &middot; MSX &middot; cartucho de 128 KB &middot; RC-743",
        ),
        claim=dict(
            en="<b>Two hidden keyboard codes: NORIKO and KAZUMI.</b> They turn "
               "on a CONTINUE that does not exist without them, and the proof "
               "is in the watcher itself: the <b>nine</b> keys it polls are "
               "exactly the letters needed to spell those two names and no "
               "others. And the gambling machine is a real slot machine &mdash; "
               "the cherry takes five of sixteen slots and is the only symbol "
               "that pays on its own. And the good ending or the bad one "
               "&mdash;the princess alive or dead&mdash; does not depend on how "
               "you play: it depends on <b>how many times you pause</b>, a "
               "finding of Manuel Pazos&rsquo;s that is pinned down here in the "
               "binary.",
            es="<b>Dos claves de teclado escondidas: NORIKO y KAZUMI.</b> "
               "Encienden un CONTINUE que sin ellas no existe, y la prueba "
               "está en el propio vigilante: las <b>nueve</b> teclas que mira "
               "son exactamente las letras que hacen falta para escribir esos "
               "dos nombres y ninguna más. Y la máquina de apostar es una "
               "tragaperras de verdad &mdash; la cereza ocupa cinco de las "
               "dieciséis casillas y es el único símbolo que paga suelto. Y el "
               "final bueno o el malo &mdash;la princesa viva o muerta&mdash; "
               "no depende de cómo juegues: depende de <b>cuántas veces "
               "pauses</b>, hallazgo de Manuel Pazos que aquí se localiza en "
               "el binario.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(32317, i)} of code, {cif(98755, i)} of data "
                          f"&middot; {cif(1526, i)} routines &middot; commented "
                          f"to <b>44.7%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(32317, i)} de código, {cif(98755, i)} de datos "
                          f"&middot; {cif(1526, i)} rutinas &middot; comentado "
                          f"al <b>44,7 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="vampirekiller",
        grupo="konami",
        titulo="Vampire Killer",
        anio=1986,
        repo="https://github.com/antxiko/VampireKiller-disassembly",
        web="https://antxiko.github.io/VampireKiller-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; 128 KB cartridge &middot; RC-744",
            es="Konami &middot; MSX2 &middot; cartucho de 128 KB &middot; RC-744",
        ),
        claim=dict(
            en="<b>The first MSX2 in the series: Dracula&rsquo;s whole castle, "
               "drawn from the ROM.</b> The 156 rooms with what each one hides, "
               "Simon, the enemies and the six bosses, checked against openMSX "
               "down to zero bytes. There are <b>33 hidden vendors who do not "
               "always sell</b>: what happens depends "
               "on how many times you hit them. And Dracula is half sprite "
               "and half drawing: the body is copied by the VDP.",
            es="<b>El primer MSX2 de la serie: el castillo de Drácula entero, "
               "dibujado desde la ROM.</b> Las 156 habitaciones con lo que "
               "esconde cada una, Simon, los enemigos y los seis jefes, "
               "cotejados contra openMSX a cero bytes. Hay <b>33 vendedores "
               "escondidos que no siempre venden</b>: lo que "
               "pasa depende de cuántas veces se les pega. Y Drácula es "
               "medio sprite y medio dibujo: el cuerpo lo copia el VDP.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(29786, i)} of code, {cif(101286, i)} of data "
                          f"&middot; {cif(1909, i)} routines &middot; commented "
                          f"to <b>49.4%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(29786, i)} de código, {cif(101286, i)} de datos "
                          f"&middot; {cif(1909, i)} rutinas &middot; comentado "
                          f"al <b>49,4 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="goemon",
        grupo="konami",
        titulo="Ganbare Goemon! Karakuri D&#333;ch&#363;",
        anio=1987,
        repo="https://github.com/antxiko/GanbareGoemon-disassembly",
        web="https://antxiko.github.io/GanbareGoemon-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; 128 KB cartridge &middot; RC-748",
            es="Konami &middot; MSX2 &middot; cartucho de 128 KB &middot; RC-748",
        ),
        claim=dict(
            en="<b>Seven stages of seven areas, 124 screens, drawn from the "
               "ROM street by street.</b> The 21 interiors with their prices, "
               "Goemon, Ebisumaru and 30 enemy types, and the <b>42 secret "
               "passages</b> walked in first person, all checked against openMSX "
               "down to zero. Plus four password keywords, two words to type in "
               "the pause, a stage menu with Q*bert or the Game Master next to "
               "it, and Konami's hidden mark written in the game's own hiragana.",
            es="<b>Siete fases de siete zonas, 124 pantallas, dibujadas desde "
               "la ROM calle a calle.</b> Los 21 interiores con sus precios, "
               "Goemon, Ebisumaru y 30 tipos de enemigo, y los <b>42 pasadizos "
               "secretos</b> que se recorren en primera persona, todo cotejado "
               "contra openMSX a cero. Y cuatro claves en la contrase&ntilde;a, "
               "dos palabras para teclear en la pausa, un men&uacute; de fases "
               "con Q*bert o el Game Master al lado, y la marca oculta de Konami "
               "escrita en el hiragana del propio juego.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(28724, i)} of code, {cif(102348, i)} of data "
                          f"&middot; {cif(1678, i)} routines &middot; commented "
                          f"to <b>42.5%</b>, none below 10%"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(28724, i)} de c&oacute;digo, {cif(102348, i)} de datos "
                          f"&middot; {cif(1678, i)} rutinas &middot; comentado al "
                          f"<b>42,5 %</b>, ninguna por debajo del 10 %"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="synthesizer",
        grupo="konami",
        titulo="Konami's Synthesizer",
        anio=1986,
        repo="https://github.com/antxiko/KonamiSynthesizer-disassembly",
        web="https://antxiko.github.io/KonamiSynthesizer-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 32 KB cartridge with a DAC &middot; RC-741",
            es="Konami &middot; MSX &middot; cartucho de 32 KB con DAC &middot; RC-741",
        ),
        claim=dict(
            en="<b>Not a game: a synthesizer that computes every note sample by "
               "sample on the Z80 and plays it through an 8-bit DAC.</b> The "
               "seven screens, the sixteen TONE EDITs and the fourteen waves, "
               "drawn from the ROM and checked against openMSX down to zero; the "
               "engine written anew gives the sixteen tones byte for byte, and "
               "what reaches the DAC is checked too. Plus the pitch, which is a "
               "loop of cycles with thirteen paddings, the noise that comes from "
               "the BIOS, and the tape with seven SAMPs that came with the "
               "cartridge.",
            es="<b>No es un juego: un sintetizador que calcula cada nota muestra "
               "a muestra en el Z80 y la toca por un DAC de 8 bits.</b> Las siete "
               "pantallas, los diecis&eacute;is TONE EDIT y las catorce ondas, "
               "dibujados desde la ROM y cotejados contra openMSX a cero; el "
               "motor escrito de nuevo da los diecis&eacute;is timbres byte a "
               "byte, y lo que llega al DAC tambi&eacute;n est&aacute; cotejado. "
               "Y la altura de la nota, que es un bucle de ciclos con trece "
               "rellenos, el ruido que sale de la BIOS y la cinta de siete SAMP "
               "que ven&iacute;a con el cartucho.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(16229, i)} of code, {cif(16539, i)} of data "
                          f"&middot; {cif(1187, i)} routines &middot; commented "
                          f"to <b>43.6%</b>, none below 10%"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(16229, i)} de c&oacute;digo, {cif(16539, i)} de datos "
                          f"&middot; {cif(1187, i)} rutinas &middot; comentado al "
                          f"<b>43,6 %</b>, ninguna por debajo del 10 %"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="nemesis2",
        grupo="konami",
        titulo="Nemesis 2",
        anio=1987,
        repo="https://github.com/antxiko/Nemesis2-disassembly",
        web="https://antxiko.github.io/Nemesis2-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 128 KB cartridge with SCC &middot; RC-751",
            es="Konami &middot; MSX &middot; cartucho de 128 KB con SCC &middot; RC-751",
        ),
        claim=dict(
            en="<b>The twelve stages built from their maps, the five bosses from "
               "their records, the 65 enemy types, the ship with its weapons and "
               "the seven that can be captured, all drawn from the ROM.</b> And "
               "what changes with the cartridge in the other slot: three words in "
               "the pause with Q*bert alongside, the equipment kept with The Maze "
               "of Galious, the ship turned penguin with Penguin Adventure. Plus "
               "three secret stages and the way back through the planets.",
            es="<b>Las doce fases montadas desde sus mapas, los cinco jefes desde "
               "sus fichas, los 65 tipos de enemigo, la nave con sus armas y las "
               "siete que se capturan, todo dibujado desde la ROM.</b> Y lo que "
               "cambia seg&uacute;n el cartucho del otro slot: tres palabras en la "
               "pausa con Q*bert al lado, el equipo guardado con The Maze of "
               "Galious, la nave hecha ping&uuml;ino con Penguin Adventure. "
               "Adem&aacute;s, tres fases secretas y la vuelta por los planetas.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(41242, i)} of code, {cif(89830, i)} of data "
                          f"&middot; {cif(2630, i)} routines &middot; commented "
                          f"to <b>43.4%</b>, none below 10%"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(41242, i)} de c&oacute;digo, {cif(89830, i)} de datos "
                          f"&middot; {cif(2630, i)} rutinas &middot; comentado al "
                          f"<b>43,4 %</b>, ninguna por debajo del 10 %"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="usas",
        grupo="konami",
        titulo="The Treasure of Usas",
        anio=1987,
        repo="https://github.com/antxiko/TreasureOfUsas-disassembly",
        web="https://antxiko.github.io/TreasureOfUsas-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; 128 KB cartridge &middot; RC-753",
            es="Konami &middot; MSX2 &middot; cartucho de 128 KB &middot; RC-753",
        ),
        claim=dict(
            en="<b>The five ruins from their tables: the 20 stages with what each "
               "screen holds, the antechambers, the outside map, the stage bosses, "
               "the enemies, and Wit and Cles with their four moods, all drawn from "
               "the ROM.</b> And what each mood changes: a double jump, walking on "
               "thin air, a different shot or blow. Plus what four other Konami "
               "cartridges give in the other slot, and the texts in Japanese and "
               "English.",
            es="<b>Las cinco ruinas desde sus tablas: las 20 fases con lo que hay en "
               "cada pantalla, las antesalas, el mapa de fuera, los jefes de fase, "
               "los enemigos, y Wit y Cles con sus cuatro estados de &aacute;nimo, "
               "todo dibujado desde la ROM.</b> Y lo que cambia cada estado: el "
               "doble salto, andar sobre el vac&iacute;o, otro disparo u otro golpe. "
               "Adem&aacute;s, lo que dan cuatro cartuchos de Konami en el otro slot "
               "y los textos en japon&eacute;s y en ingl&eacute;s.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(41458, i)} of code, {cif(89614, i)} of data "
                          f"&middot; {cif(2536, i)} routines &middot; commented "
                          f"to <b>40.1%</b>, none below 10%"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(41458, i)} de c&oacute;digo, {cif(89614, i)} de datos "
                          f"&middot; {cif(2536, i)} rutinas &middot; comentado al "
                          f"<b>40,1 %</b>, ninguna por debajo del 10 %"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="shalom",
        grupo="konami",
        titulo="Shalom: Knightmare III",
        anio=1987,
        repo="https://github.com/antxiko/Shalom-disassembly",
        web="https://antxiko.github.io/Shalom-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 256 KB cartridge &middot; RC-754",
            es="Konami &middot; MSX &middot; cartucho de 256 KB &middot; RC-754",
        ),
        claim=dict(
            en="<b>The 512-room world and its dungeons, 268 characters with their "
               "names, the nine bosses and the story in eight panels, all drawn "
               "from the ROM.</b> The 902 Japanese texts taken out with the "
               "cartridge's font table, 42 tunes from its sound engine, and what "
               "the code says: a cloak that stops half the hits and a password "
               "that is the whole game.",
            es="<b>El mundo de 512 salas y sus mazmorras, 268 personajes con su "
               "nombre, los nueve jefes y la historia en ocho vi&ntilde;etas, todo "
               "dibujado desde la ROM.</b> Los 902 textos en japon&eacute;s sacados "
               "con la tabla de la fuente del cartucho, 42 m&uacute;sicas de su "
               "motor de sonido y lo que dice el c&oacute;digo: una capa que para "
               "la mitad de los golpes y una contrase&ntilde;a que es la partida "
               "entera.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(54779, i)} of code, {cif(207365, i)} of data "
                          f"&middot; {cif(3418, i)} routines &middot; commented "
                          f"to <b>42.7%</b>, none below 10%"),
            es=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(54779, i)} de c&oacute;digo, {cif(207365, i)} de datos "
                          f"&middot; {cif(3418, i)} rutinas &middot; comentado al "
                          f"<b>42,7 %</b>, ninguna por debajo del 10 %"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="metalgear",
        grupo="konami",
        titulo="Metal Gear",
        anio=1987,
        repo="https://github.com/antxiko/MetalGear-disassembly",
        web="https://antxiko.github.io/MetalGear-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; 128 KB cartridge &middot; RC-750",
            es="Konami &middot; MSX2 &middot; cartucho de 128 KB &middot; RC-750",
        ),
        claim=dict(
            en="<b>All of Outer Heaven from its tables: 235 rooms in 9 zones, "
               "joined by their lifts, 154 doors, 64 actor types, Metal Gear and "
               "the Hind D, drawn from the ROM.</b> The rooms match Manuel "
               "Pazos&rsquo;s reference images point for point (thank you, "
               "Manuel); the check against openMSX is still to be done. And five "
               "passwords in the pause, tape saving with F5, what each item "
               "does, and Metal Gear, which only falls to sixteen bombs in order.",
            es="<b>Outer Heaven entero desde sus tablas: 235 salas en 9 zonas, "
               "unidas por sus ascensores, 154 puertas, 64 tipos de actor, Metal "
               "Gear y el Hind D, dibujados desde la ROM.</b> Las salas casan "
               "punto por punto con las im&aacute;genes de referencia de Manuel "
               "Pazos (gracias, Manuel); el cotejo contra openMSX est&aacute; "
               "pendiente. Y cinco claves en la pausa, la cinta con F5, lo que "
               "hace cada objeto y Metal Gear, que solo cae con diecis&eacute;is "
               "bombas en orden.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(35620, i)} of code, {cif(95452, i)} of data "
                          f"&middot; {cif(2190, i)} routines &middot; commented "
                          f"to <b>46.8%</b>, none below 10%"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(35620, i)} de c&oacute;digo, {cif(95452, i)} de datos "
                          f"&middot; {cif(2190, i)} rutinas &middot; comentado al "
                          f"<b>46,8 %</b>, ninguna por debajo del 10 %"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="galious",
        grupo="konami",
        titulo="The Maze of Galious",
        anio=1987,
        repo="https://github.com/antxiko/MazeOfGalious-disassembly",
        web="https://antxiko.github.io/MazeOfGalious-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 128 KB cartridge &middot; RC-749",
            es="Konami &middot; MSX &middot; cartucho de 128 KB &middot; RC-749",
        ),
        claim=dict(
            en="<b>The castle and ten worlds, all 321 rooms, drawn from the ROM "
               "and laid out by their neighbours.</b> Popolon and Aphrodite, the "
               "sprite sets, the ten bosses (character mosaics, not sprites), "
               "the 47 items and the shops, all checked against openMSX down to "
               "zero. Plus the black rooms that turn out to be hints and shops, "
               "ZEUS in the pause to continue, the character sitting on a cup "
               "with F2, and what Q*bert next to it gives you.",
            es="<b>El castillo y diez mundos, las 321 salas, dibujadas desde la "
               "ROM y colocadas por sus vecinas.</b> Popolon y Afrodita, los "
               "juegos de sprites, los diez jefes (mosaicos de caracteres, no "
               "sprites), los 47 objetos y las tiendas, todo cotejado contra "
               "openMSX a cero. Y las salas negras que resultan ser pistas y "
               "tiendas, ZEUS en la pausa para continuar, el personaje sentado "
               "en una taza con F2 y lo que da Q*bert al lado.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(53613, i)} of code, {cif(77459, i)} of data "
                          f"&middot; {cif(3423, i)} routines &middot; commented "
                          f"to <b>40.1%</b>, none below 10%"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(53613, i)} de c&oacute;digo, {cif(77459, i)} de datos "
                          f"&middot; {cif(3423, i)} rutinas &middot; comentado al "
                          f"<b>40,1 %</b>, ninguna por debajo del 10 %"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="kingkong2",
        grupo="konami",
        titulo="King Kong 2: Yomigaeru Densetsu",
        anio=1986,
        repo="https://github.com/antxiko/KingKong2-disassembly",
        web="https://antxiko.github.io/KingKong2-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; 128 KB cartridge &middot; RC-745",
            es="Konami &middot; MSX2 &middot; cartucho de 128 KB &middot; RC-745",
        ),
        claim=dict(
            en="<b>A 140-screen island, drawn from the ROM, with what every "
               "screen hides</b>: 15 passages, 37 pieces of scenery that can be "
               "removed, the items and who talks. Mitchel, the 55 named enemies "
               "and <b>five bosses that are not sprites</b>, painted by the VDP "
               "and checked against openMSX down to zero bytes. Three endings "
               "that depend on the days and on how many times you continue, and "
               "an axe that only works against one enemy.",
            es="<b>Una isla de 140 pantallas, dibujada desde la ROM, con lo que "
               "esconde cada una</b>: 15 pasadizos, 37 cosas de decorado que se "
               "quitan, los objetos y quién habla. Mitchel, los 55 enemigos con "
               "nombre y <b>cinco jefes que no son sprites</b>, pintados por el "
               "VDP y cotejados contra openMSX a cero bytes. Tres finales que "
               "dependen de los días y de las veces que continúas, y un hacha "
               "que solo sirve contra un enemigo.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(37983, i)} of code, {cif(93089, i)} of data "
                          f"&middot; {cif(2414, i)} routines &middot; commented "
                          f"to <b>40.1%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(37983, i)} de código, {cif(93089, i)} de datos "
                          f"&middot; {cif(2414, i)} rutinas &middot; comentado "
                          f"al <b>40,1 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="qbert",
        grupo="konami",
        titulo="Q*bert",
        anio=1986,
        repo="https://github.com/antxiko/Qbert-disassembly",
        web="https://antxiko.github.io/Qbert-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 32 KB cartridge &middot; RC-746",
            es="Konami &middot; MSX &middot; cartucho de 32 KB &middot; RC-746",
        ),
        claim=dict(
            en="<b>The cubes roll like dice</b>: each one is one of the 24 "
               "rotations of a cube, and a stage is cleared with <b>five "
               "finished in a row</b>, not by painting the pyramid. The 50 "
               "stages, the bonus stage and the duel drawn from the ROM and "
               "checked against openMSX down to zero bytes. A two-player duel "
               "settled by rock, paper, scissors, a hidden life and a moai.",
            es="<b>Los cubos ruedan como dados</b>: cada uno es uno de los 24 "
               "giros de un cubo, y la fase se acaba con <b>cinco acabados en "
               "línea</b>, no pintando la pirámide. Las 50 fases, la "
               "bonificación y el duelo dibujados desde la ROM y cotejados "
               "contra openMSX a cero bytes. Un duelo de dos que se desempata a "
               "piedra, papel o tijera, una vida escondida y un moái.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(11743, i)} of code, {cif(21025, i)} of data "
                          f"&middot; {cif(788, i)} routines &middot; commented "
                          f"to <b>78.1%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(11743, i)} de código, {cif(21025, i)} de datos "
                          f"&middot; {cif(788, i)} rutinas &middot; comentado "
                          f"al <b>78,1 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="hinotori",
        grupo="konami",
        titulo="Hinotori",
        anio=1987,
        repo="https://github.com/antxiko/Hinotori-disassembly",
        web="https://antxiko.github.io/Hinotori-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; 128 KB cartridge &middot; RC-747",
            es="Konami &middot; MSX2 &middot; cartucho de 128 KB &middot; RC-747",
        ),
        claim=dict(
            en="<b>With King Kong 2 next to it, it boots King Kong 2</b> and "
               "saves its game to tape with F4. Seventeen cheat passwords, one "
               "named after a designer in the credits and one in lower case "
               "that can never be typed. The six stages, their rooms and the "
               "18 gates that join them drawn from the ROM and checked "
               "against openMSX.",
            es="<b>Con King Kong 2 al lado, arranca King Kong 2</b> y le graba "
               "la partida en cinta con F4. Diecisiete contraseñas de truco, "
               "una con el apodo de un diseñador de los créditos y otra en "
               "minúsculas que no se puede escribir nunca. Las seis fases, sus "
               "salas y las 18 puertas que las unen dibujadas desde la ROM y "
               "cotejadas contra openMSX.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(32229, i)} of code, {cif(98843, i)} of data "
                          f"&middot; {cif(1944, i)} routines &middot; commented "
                          f"to <b>40.4%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(32229, i)} de código, {cif(98843, i)} de datos "
                          f"&middot; {cif(1944, i)} rutinas &middot; comentado "
                          f"al <b>40,4 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="twinbee",
        grupo="konami",
        titulo="Twin Bee",
        anio=1986,
        repo="https://github.com/antxiko/TwinBee-disassembly",
        web="https://antxiko.github.io/TwinBee-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 32 KB cartridge &middot; RC-740",
            es="Konami &middot; MSX &middot; cartucho de 32 KB &middot; RC-740",
        ),
        claim=dict(
            en="<b>Only half a ship is in the ROM.</b> Each sprite pattern "
               "stores its <b>left half</b>; the right half is worked out by "
               "flipping every byte bit for bit, which is why everything that "
               "flies in this game is symmetric. And the demo is a "
               "<b>recorded game</b>: twenty-eight joystick readings fed in "
               "through the player's own door, with the Z80's R register set "
               "to zero so the randomness comes out the same every time.",
            es="<b>En la ROM solo está media nave.</b> De cada patrón de "
               "sprite se guarda la <b>mitad izquierda</b>; la derecha la "
               "calcula el cartucho invirtiendo cada byte bit a bit, y por eso "
               "todo lo que vuela en este juego es simétrico. Y la "
               "demostración es una <b>partida grabada</b>: veintiocho "
               "lecturas de mando metidas por la puerta del jugador, con el "
               "registro R del Z80 puesto a cero para que el azar salga "
               "siempre igual.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(14406, i)} of code, {cif(18362, i)} of data "
                          f"&middot; {cif(1000, i)} routines &middot; commented "
                          f"to <b>41.4%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(14406, i)} de código, {cif(18362, i)} de datos "
                          f"&middot; {cif(1000, i)} rutinas &middot; comentado "
                          f"al <b>41,4 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="boxing",
        grupo="konami",
        titulo="Konami's Boxing",
        anio=1985,
        repo="https://github.com/antxiko/Boxing-disassembly",
        web="https://antxiko.github.io/Boxing-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 32 KB cartridge &middot; RC-736",
            es="Konami &middot; MSX &middot; cartucho de 32 KB &middot; RC-736",
        ),
        claim=dict(
            en="<b>Six opponents out of three figure archives, and still six "
               "faces.</b> There are six names in the table at 0x5661 and the "
               "figures come out of a table of <b>three</b> words, but every "
               "opponent figure hides one piece more that only the second "
               "round paints: SANCHESS's long hair, CHINA KHAN's pigtail, "
               "MOAI Jr.'s face &mdash;and only the moai changes colour. And "
               "the scorecard is kept upside down &mdash; it adds up "
               "<b>faults</b> and finishes with <code>10 - faults</code>, "
               "which is the ten-point must system of real boxing.",
            es="<b>Seis rivales de tres archivos de figuras, y aun así seis "
               "caras.</b> Los nombres son seis en la tabla de 0x5661 y las "
               "figuras salen de una tabla de <b>tres</b> palabras, pero cada "
               "figura de rival esconde una pieza de más que solo pinta la "
               "segunda vuelta: el pelo largo de SANCHESS, la coleta de CHINA "
               "KHAN, la cara de MOAI Jr. &mdash;y solo el moai cambia de "
               "color. Y la puntuación se lleva al revés &mdash;va sumando "
               "<b>faltas</b> y al final hace <code>10 - faltas</code>, que es "
               "el sistema de los diez puntos del boxeo de verdad.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(6932, i)} of code, {cif(25836, i)} of data "
                          f"&middot; {cif(475, i)} routines &middot; commented "
                          f"to <b>52.6%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(6932, i)} de código, {cif(25836, i)} de datos "
                          f"&middot; {cif(475, i)} rutinas &middot; comentado "
                          f"al <b>52,6 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="yiearkungfu2",
        grupo="konami",
        titulo="Yie Ar Kung-Fu II",
        anio=1985,
        repo="https://github.com/antxiko/YieArKungFu2-disassembly",
        web="https://antxiko.github.io/YieArKungFu2-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 32 KB cartridge &middot; RC-737",
            es="Konami &middot; MSX &middot; cartucho de 32 KB &middot; RC-737",
        ),
        claim=dict(
            en="<b>It looks for its own first part in the next slot.</b> "
               "Before installing the interrupt hook it scans the four slots "
               "and takes two 16-byte sums, and it tells the <b>two builds</b> "
               "of Yie Ar Kung-Fu (RC-725) apart. Inside, half a screen: the "
               "scenery is drawn only on the left and the right half is the "
               "same patterns with <b>all eight bits reversed</b>.",
            es="<b>Busca a su primera parte en la ranura de al lado.</b> Antes "
               "de instalar el gancho de interrupción rastrea las cuatro "
               "ranuras y toma dos sumas de 16 bytes, y distingue las <b>dos "
               "compilaciones</b> del Yie Ar Kung-Fu (RC-725). Dentro, media "
               "pantalla: el decorado se dibuja solo por la izquierda y la "
               "derecha son los mismos patrones con <b>los ocho bits del "
               "revés</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(13725, i)} of code, {cif(19043, i)} of data "
                          f"&middot; {cif(1027, i)} routines &middot; commented "
                          f"to <b>40.9%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(13725, i)} de código, {cif(19043, i)} de datos "
                          f"&middot; {cif(1027, i)} rutinas &middot; comentado "
                          f"al <b>40,9 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="yiearkungfu",
        grupo="konami",
        titulo="Yie Ar Kung-Fu",
        anio=1985,
        repo="https://github.com/antxiko/YieArKungFu-disassembly",
        web="https://antxiko.github.io/YieArKungFu-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-725",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-725",
        ),
        claim=dict(
            en="The cartridge&rsquo;s <b>two builds</b> collated instruction "
               "by instruction: 95% of their bytes differ and <b>97% of their "
               "instructions match</b>. What actually changes is a mask that "
               "the hard one makes <b>depend on the level</b> &mdash; and the "
               "fact that only that one carries Konami&rsquo;s hidden mark.",
            es="Las <b>dos compilaciones</b> del cartucho cotejadas "
               "instrucción a instrucción: difieren en el 95 % de los bytes y "
               "coinciden en el <b>97 % de las instrucciones</b>. Lo que "
               "cambia de verdad es una máscara que la difícil hace "
               "<b>depender del nivel</b> &mdash;y que solo esa lleva la "
               "marca oculta de Konami.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(7494, i)} of code, {cif(8890, i)} of data "
                          f"&middot; {cif(568, i)} routines &middot; commented "
                          f"to <b>44.0%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(7494, i)} de código, {cif(8890, i)} de datos "
                          f"&middot; {cif(568, i)} rutinas &middot; comentado "
                          f"al <b>44,0 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="tennis",
        grupo="konami",
        titulo="Konami's Tennis",
        anio=1984,
        repo="https://github.com/antxiko/KonamisTennis-disassembly",
        web="https://antxiko.github.io/KonamisTennis-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-720",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-720",
        ),
        claim=dict(
            en="The screen&rsquo;s three thirds painted with <b>a single "
               "loop that reads its own output</b>, the colour table kept "
               "<b>underneath</b> the pattern table, and every player built "
               "from <b>five stacked sprites</b>. The chair umpire has three "
               "faces so he can follow the ball with his eyes.",
            es="Los tres tercios de la pantalla pintados con <b>un solo "
               "bucle que se lee a sí mismo</b>, la tabla de colores "
               "<b>debajo</b> de la de patrones, y cada tenista montado con "
               "<b>cinco sprites apilados</b>. El juez de silla tiene tres "
               "caras para seguir la pelota con los ojos.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(7882, i)} of code, {cif(8502, i)} of data "
                          f"&middot; {cif(492, i)} routines &middot; commented "
                          f"to <b>32.4%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(7882, i)} de código, {cif(8502, i)} de datos "
                          f"&middot; {cif(492, i)} rutinas &middot; comentado "
                          f"al <b>32,4 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="hypersports1",
        grupo="konami",
        titulo="Hyper Sports 1",
        anio=1984,
        repo="https://github.com/antxiko/HyperSports1-disassembly",
        web="https://antxiko.github.io/HyperSports1-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-715",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-715",
        ),
        claim=dict(
            en="Its four events are written into the ROM as plain text &mdash; "
               "DIVING, TRAMPOLINE, LONG HORSE, HORIZONTAL BAR &mdash; and two "
               "players take turns by swapping the whole block of state. Unlike "
               "its Hyper Olympic siblings, it carries <b>no hidden Konami mark</b>.",
            es="Sus cuatro pruebas están escritas en la ROM como texto llano "
               "&mdash; DIVING, TRAMPOLINE, LONG HORSE, HORIZONTAL BAR &mdash; y "
               "dos jugadores se turnan intercambiando el bloque entero de estado. "
               "A diferencia de sus hermanos Hyper Olympic, <b>no lleva marca "
               "oculta de Konami</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5953, i)} of code, {cif(10431, i)} of data "
                          f"&middot; {cif(386, i)} routines &middot; commented "
                          f"to <b>25.1%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5953, i)} de código, {cif(10431, i)} de datos "
                          f"&middot; {cif(386, i)} rutinas &middot; comentado "
                          f"al <b>25,1 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="hypersports2",
        grupo="konami",
        titulo="Hyper Sports 2",
        anio=1984,
        repo="https://github.com/antxiko/HyperSports2-disassembly",
        web="https://antxiko.github.io/HyperSports2-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-717",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-717",
        ),
        claim=dict(
            en="Skeet shooting, archery and weight lifting. The bow scores with "
               "<b>Pythagoras and no square root</b>, against ring radii already "
               "squared; the clays are not random but read bit by bit from two "
               "tables; and a lift is good only when <b>three judges&rsquo; "
               "lights</b> come on, one every 0x20 frames.",
            es="Tiro al plato, tiro con arco y halterofilia. El arco acierta con "
               "<b>Pitágoras y sin raíz cuadrada</b>, contra radios de anillo ya "
               "elevados al cuadrado; los platos no salen al azar, sino leídos "
               "bit a bit de dos tablas; y un levantamiento solo vale cuando se "
               "encienden <b>las tres luces del jurado</b>, una cada 0x20 cuadros.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(6956, i)} of code, {cif(9428, i)} of data "
                          f"&middot; {cif(500, i)} routines &middot; commented "
                          f"to <b>22.7%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(6956, i)} de código, {cif(9428, i)} de datos "
                          f"&middot; {cif(500, i)} rutinas &middot; comentado "
                          f"al <b>22,7 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="hypersports3",
        grupo="konami",
        titulo="Hyper Sports 3",
        anio=1985,
        repo="https://github.com/antxiko/HyperSports3-disassembly",
        web="https://antxiko.github.io/HyperSports3-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 32 KB cartridge &middot; RC-733",
            es="Konami &middot; MSX &middot; cartucho de 32 KB &middot; RC-733",
        ),
        claim=dict(
            en="Four events and four different ways of moving the screen: a "
               "circuit that is <b>not in VRAM</b> but in two RAM windows, a "
               "runway stored twice to move half a tile at a time, half a "
               "sheet of ice <b>mirrored by hand</b>, and a cyclist who is "
               "<b>not a sprite but four tiles</b> with eight one-pixel "
               "copies. Plus a demo nobody plays: <b>it is a recording</b>.",
            es="Cuatro pruebas y cuatro maneras distintas de mover la "
               "pantalla: un circuito que <b>no está en la VRAM</b> sino en "
               "dos ventanas de la RAM, una pista guardada dos veces para "
               "moverse medio tile cada vez, medio campo de hielo <b>espejado "
               "a mano</b> y un ciclista que <b>no es un sprite sino cuatro "
               "casillas</b> con ocho copias corridas un píxel. Y una "
               "demostración que no la juega nadie: <b>está grabada</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(14410, i)} of code, {cif(18358, i)} of data "
                          f"&middot; {cif(931, i)} routines &middot; commented "
                          f"to <b>34.5%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(14410, i)} de código, {cif(18358, i)} de datos "
                          f"&middot; {cif(931, i)} rutinas &middot; comentado "
                          f"al <b>34,5 %</b>"),
        ),
        nota=dict(
            en="The world records live in <b>RAM</b>, because the game "
               "overwrites them.",
            es="Los récords del mundo viven en la <b>RAM</b>, porque el juego "
               "los sobrescribe.",
        ),
    ),
    dict(
        clave="gamemaster",
        grupo="konami",
        titulo="Konami&rsquo;s Game Master",
        anio=1986,
        repo="https://github.com/antxiko/GameMaster-disassembly",
        web="https://antxiko.github.io/GameMaster-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-735",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-735",
        ),
        claim=dict(
            en="Not a game: the <b>cheat cartridge</b>. It plugs in beside "
               "another one, works out which game it is by <b>adding up 256 "
               "bytes</b> of its ROM, and patches that game&rsquo;s start-up "
               "<b>in RAM</b> to take over its interrupt. Its &ldquo;cheat "
               "active&rdquo; light is <b>the CAPS LED</b>.",
            es="No es un juego: es el <b>cartucho de trucos</b>. Se enchufa "
               "junto a otro, averigua qué juego es <b>sumando 256 bytes</b> "
               "de su ROM, y le parchea el arranque <b>en la RAM</b> para "
               "quedarse con su interrupción. Su aviso de truco activo es "
               "<b>el LED de CAPS</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(10522, i)} of code, {cif(5862, i)} of data "
                          f"&middot; {cif(663, i)} routines &middot; commented "
                          f"to <b>22,1 %</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(10522, i)} de código, {cif(5862, i)} de datos "
                          f"&middot; {cif(663, i)} rutinas &middot; comentado "
                          f"al <b>22,1 %</b>"),
        ),
        nota=dict(
            en="The only commercial MSX cartridge whose entire job is to read "
               "and modify another cartridge. It recognises <b>28 games</b>.",
            es="El único cartucho comercial de MSX cuyo trabajo entero "
               "consiste en leer y modificar otro cartucho. Reconoce "
               "<b>28 juegos</b>.",
        ),
    ),
    dict(
        clave="gamemaster2",
        grupo="konami",
        titulo="Konami&rsquo;s Game Master 2",
        anio=1987,
        repo="https://github.com/antxiko/GameMaster2-disassembly",
        web="https://antxiko.github.io/GameMaster2-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 128 KB cartridge with SRAM &middot; RC-755",
            es="Konami &middot; MSX &middot; cartucho de 128 KB con SRAM &middot; RC-755",
        ),
        claim=dict(
            en="The <b>cheat cartridge</b>, second round: it gets into "
               "<b>30 games</b>, MSX2 ones too, saves to disk or to its own "
               "<b>SRAM</b>, and on its own brings a two-player <b>Tennis and "
               "Hockey</b> and a <b>biorhythm</b>.",
            es="El <b>cartucho de trucos</b>, segunda parte: se cuela en "
               "<b>30 juegos</b>, también de MSX2, graba en disco o en su propia "
               "<b>SRAM</b> y, solo, trae un <b>Tennis and Hockey</b> para dos y "
               "un <b>biorritmo</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(36633, i)} of code, {cif(94439, i)} of data "
                          f"&middot; {cif(2338, i)} routines &middot; commented "
                          f"to <b>40.1%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(36633, i)} de código, {cif(94439, i)} de datos "
                          f"&middot; {cif(2338, i)} rutinas &middot; comentado "
                          f"al <b>40,1 %</b>"),
        ),
        nota=dict(
            en="24 screens drawn from the ROM, on MSX and MSX2, and nine tunes "
               "from its own engine, all checked against openMSX.",
            es="24 pantallas dibujadas desde la ROM, en MSX y en MSX2, y nueve "
               "músicas de su propio motor, todo cotejado con openMSX.",
        ),
    ),
    dict(
        clave="pennantrace",
        grupo="konami",
        titulo="The Pro Yakyuu Gekitotsu Pennant Race",
        anio=1988,
        repo="https://github.com/antxiko/PennantRace-disassembly",
        web="https://antxiko.github.io/PennantRace-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; 128 KB MegaROM with SCC &middot; RC-757",
            es="Konami &middot; MSX2 &middot; MegaROM de 128 KB con SCC &middot; RC-757",
        ),
        claim=dict(
            en="Konami's <b>MSX2 baseball</b>: six teams, a <b>PENNANT</b> league "
               "and <b>TEAM EDIT</b>, which saves to disk or to the <b>Game Master "
               "2</b>'s SRAM. The rules, as the code has them.",
            es="El <b>béisbol de Konami para MSX2</b>: seis equipos, una liga "
               "<b>PENNANT</b> y <b>TEAM EDIT</b>, que graba en disco o en la SRAM "
               "del <b>Game Master 2</b>. Las reglas, como las tiene el código.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(50191, i)} of code, {cif(80881, i)} of data "
                          f"&middot; {cif(2933, i)} routines &middot; commented "
                          f"to <b>43.7%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(50191, i)} de código, {cif(80881, i)} de datos "
                          f"&middot; {cif(2933, i)} rutinas &middot; comentado "
                          f"al <b>43,7 %</b>"),
        ),
        nota=dict(
            en="26 PSG and SCC tunes from its own engine and 32 pictures drawn "
               "from the ROM, 8 of them animated (the batter, the pitcher, the "
               "fielders, the intro), and the menus, checked against openMSX.",
            es="26 músicas de PSG y SCC de su propio motor y 32 imágenes dibujadas "
               "desde la ROM, 8 animadas (el bateador, el lanzador, los "
               "jugadores, la presentación), y los menús, cotejadas con openMSX.",
        ),
    ),
    dict(
        clave="pennantrace2",
        grupo="konami",
        titulo="Gekitotsu Pennant Race 2",
        anio=1989,
        repo="https://github.com/antxiko/PennantRace2-disassembly",
        web="https://antxiko.github.io/PennantRace2-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; 128 KB MegaROM with SCC &middot; RC-766",
            es="Konami &middot; MSX2 &middot; MegaROM de 128 KB con SCC &middot; RC-766",
        ),
        claim=dict(
            en="The second <b>MSX2 baseball</b> from Konami: two stadiums, six teams "
               "(animals, heroes...), a league and TEAM EDIT. The <b>ERA</b> of each "
               "pitcher is not in the ROM: the game <b>works it out</b> from his other "
               "figures. And a <b>SELECT trick</b> to hand each role to either pad.",
            es="El segundo <b>béisbol de Konami para MSX2</b>: dos estadios, seis "
               "equipos (animales, héroes...), una liga y TEAM EDIT. El <b>防御率</b> "
               "de cada lanzador no está en la ROM: el juego lo <b>calcula</b> con sus "
               "otras cifras. Y un <b>truco de SELECT</b> para dar cada papel a un mando.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(54945, i)} of code, {cif(76127, i)} of data "
                          f"&middot; {cif(3533, i)} routines &middot; commented "
                          f"to <b>40.4%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(54945, i)} de código, {cif(76127, i)} de datos "
                          f"&middot; {cif(3533, i)} rutinas &middot; comentado "
                          f"al <b>40,4 %</b>"),
        ),
        nota=dict(
            en="Both stadiums whole, the pitching screen, the swing, the signs and "
               "the team sheet drawn from the ROM, the six teams with every player, "
               "and 17 PSG and SCC tunes from its own engine, all checked against "
               "openMSX.",
            es="Los dos estadios enteros, la pantalla del lanzamiento, el swing, los "
               "rótulos y la hoja dibujados desde la ROM, los seis equipos con todos "
               "sus jugadores y 17 músicas de PSG y SCC de su propio motor, todo "
               "cotejado con openMSX.",
        ),
    ),
    dict(
        clave="metalgear2",
        grupo="konami",
        titulo="Metal Gear 2: Solid Snake",
        anio=1990,
        repo="https://github.com/antxiko/MetalGear2-disassembly",
        web="https://antxiko.github.io/MetalGear2-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; 512 KB MegaROM with SCC &middot; RC-767",
            es="Konami &middot; MSX2 &middot; MegaROM de 512 KB con SCC &middot; RC-767",
        ),
        claim=dict(
            en="<b>All of Zanzibar Land painted by the cartridge itself</b>: 20 zones, "
               "274 rooms and 57 special rooms, Snake, the enemies and the eleven boss "
               "fights, checked against openMSX. Every transceiver conversation, a "
               "<b>debug monitor</b> switched off by two bytes, an MSX that says "
               "<b>VRAM:OIK</b> and a radio that only plays with the cigarettes.",
            es="<b>Zanzibar Land entera pintada por el propio cartucho</b>: 20 zonas, "
               "274 salas y 57 especiales, Snake, los enemigos y las once peleas, "
               "cotejados con openMSX. Todas las conversaciones del transceptor, un "
               "<b>monitor de depuraci&oacute;n</b> apagado con dos bytes, un MSX que "
               "dice <b>VRAM:OIK</b> y una radio que solo suena con el tabaco.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(524288, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(118147, i)} of code, {cif(406141, i)} of data "
                          f"&middot; {cif(7673, i)} routines &middot; commented "
                          f"to <b>45.9%</b>"),
            es=lambda i: (f"{cif(524288, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(118147, i)} de código, {cif(406141, i)} de datos "
                          f"&middot; {cif(7673, i)} rutinas &middot; comentado "
                          f"al <b>45,9 %</b>"),
        ),
        nota=dict(
            en="The maps with their enemies, Snake's 98 drawings, the weapons, the "
               "equipment, the radar, the portraits, the intro and the ending painted "
               "by the cartridge running, the texts and 44 PSG and SCC tunes from its "
               "own engine, all checked against openMSX.",
            es="Los mapas con sus enemigos, los 98 dibujos de Snake, las armas, el "
               "equipo, el radar, los retratos, la presentación y el final pintados "
               "por el cartucho ejecutado, los textos y 44 músicas de PSG y SCC de su "
               "propio motor, todo cotejado con openMSX.",
        ),
    ),
    dict(
        clave="spacemanbow",
        grupo="konami",
        titulo="Space Manbow",
        anio=1989,
        repo="https://github.com/antxiko/SpaceManbow-disassembly",
        web="https://antxiko.github.io/SpaceManbow-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; 256 KB MegaROM with SCC &middot; RC-768",
            es="Konami &middot; MSX2 &middot; MegaROM de 256 KB con SCC &middot; RC-768",
        ),
        claim=dict(
            en="<b>The nine stages drawn whole from the ROM</b> with the cartridge's own "
               "map engine, checked tile by tile. Every capsule, the enemies and the nine "
               "bosses played by the cartridge, a <b>demo recorder</b> left inside, debug "
               "keys behind one byte and a stage tune that <b>never repeats</b>.",
            es="<b>Las nueve fases dibujadas enteras desde la ROM</b> con el motor del mapa "
               "del propio cartucho, cotejadas casilla a casilla. Cada c&aacute;psula, los "
               "enemigos y los nueve jefes jugados por el cartucho, un <b>grabador de "
               "demostraciones</b> que se qued&oacute; dentro, teclas de depuraci&oacute;n "
               "detr&aacute;s de un byte y una m&uacute;sica que <b>no se repite nunca</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(45520, i)} of code, {cif(216624, i)} of data "
                          f"&middot; {cif(3142, i)} routines &middot; commented "
                          f"to <b>40.9%</b>"),
            es=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(45520, i)} de código, {cif(216624, i)} de datos "
                          f"&middot; {cif(3142, i)} rutinas &middot; comentado "
                          f"al <b>40,9 %</b>"),
        ),
        nota=dict(
            en="The stages and the logo drawn from the ROM; the ship, the enemies, the "
               "bosses, the intro and the ending in GIF played by the cartridge at the "
               "pace measured in openMSX; 19 SCC tunes from its own engine, checked "
               "against openMSX.",
            es="Las fases y el logotipo dibujados desde la ROM; la nave, los enemigos, "
               "los jefes, la presentación y el final en GIF jugados por el cartucho al "
               "ritmo medido en openMSX; 19 músicas del SCC de su propio motor, "
               "cotejadas con openMSX.",
        ),
    ),
    dict(
        clave="quarth",
        grupo="konami",
        titulo="Quarth",
        anio=1990,
        repo="https://github.com/antxiko/Quarth-disassembly",
        web="https://antxiko.github.io/Quarth-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; 128 KB MegaROM with SCC &middot; RC-769",
            es="Konami &middot; MSX2 &middot; MegaROM de 128 KB con SCC &middot; RC-769",
        ),
        claim=dict(
            en="The ten stages, the three demos and the ending <b>recorded in openMSX</b> "
               "frame by frame and painted by our own code. A <b>rules caption</b> the game "
               "never shows, a demo recorder nobody switches on and the <b>Metal Gear 2</b> "
               "sound engine inside.",
            es="Las diez fases, las tres demostraciones y el final <b>grabados en openMSX</b> "
               "cuadro a cuadro y pintados con c&oacute;digo nuestro. Un <b>r&oacute;tulo de "
               "reglas</b> que el juego no ense&ntilde;a nunca, un grabador de demostraciones "
               "que nadie enciende y el motor de sonido de <b>Metal Gear 2</b> dentro.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(19889, i)} of code, {cif(111183, i)} of data "
                          f"&middot; {cif(1234, i)} routines &middot; commented "
                          f"to <b>40.3%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(19889, i)} de código, {cif(111183, i)} de datos "
                          f"&middot; {cif(1234, i)} rutinas &middot; comentado "
                          f"al <b>40,3 %</b>"),
        ),
        nota=dict(
            en="The menu, the three modes, the ten stages, the pause and losing in GIF, "
               "the intro, the demos and the ending whole; the texts and credits, and "
               "19 SCC tunes from its own engine, checked against openMSX.",
            es="El menú, los tres modos, las diez fases, la pausa y perder en GIF, la "
               "presentación, las demostraciones y el final enteros; los textos y los "
               "créditos, y 19 músicas del SCC de su propio motor, cotejadas con openMSX.",
        ),
    ),
    dict(
        clave="uranaisensation",
        grupo="konami-disco",
        titulo="Konami's Uranai Sensation",
        anio=1988,
        repo="https://github.com/antxiko/UranaiSensation-disassembly",
        web="https://antxiko.github.io/UranaiSensation-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; 720 KB disk &middot; RA003",
            es="Konami &middot; MSX2 &middot; disquete de 720 KB &middot; RA003",
        ),
        claim=dict(
            en="The first <b>disk</b> in the series: no MSX-DOS, a boot of its own and 41 "
               "parts loaded by sector. Four fortunes &mdash; blood type, omikuji, "
               "horoscope, palm reading &mdash; with their screens <b>painted by running "
               "the disk</b> and their texts translated. The blood-type percentage is the "
               "sum of three tables, and the omikuji's luck is a byte of the "
               "<b>sound driver's code</b>.",
            es="El primer <b>disquete</b> de la serie: sin MSX-DOS, con un arranque propio "
               "y 41 partes cargadas por sector. Las cuatro adivinaciones &mdash;grupo "
               "sangu&iacute;neo, omikuji, hor&oacute;scopo, lectura de la mano&mdash; con "
               "sus pantallas <b>pintadas ejecutando el disco</b> y sus textos traducidos. "
               "El porcentaje del grupo sangu&iacute;neo es la suma de tres tablas, y la "
               "suerte de la omikuji, un byte del <b>c&oacute;digo del sonido</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(1440, i)} sectors &middot; <b>0</b> unexplained "
                          f"&middot; rebuilds the disk <b>byte for byte</b> &middot; "
                          f"{cif(59164, i)} of code, {cif(60132, i)} of data "
                          f"&middot; {cif(4234, i)} routines &middot; commented "
                          f"to <b>0.3%</b>"),
            es=lambda i: (f"{cif(1440, i)} sectores &middot; <b>0</b> sin explicar "
                          f"&middot; rehace el disco <b>byte a byte</b> &middot; "
                          f"{cif(59164, i)} de código, {cif(60132, i)} de datos "
                          f"&middot; {cif(4234, i)} rutinas &middot; comentado "
                          f"al <b>0,3 %</b>"),
        ),
        nota=dict(
            en="Every sector of the disk with its owner; the screens from our own Z80 and "
               "V9938 running the disk, the main one checked against openMSX (0 bytes "
               "different in the 128 KB of VRAM); the eight omikuji levels forced.",
            es="Cada sector del disco con su dueño; las pantallas, de nuestro propio Z80 y "
               "V9938 ejecutando el disco, la principal cotejada con openMSX (0 bytes "
               "distintos en los 128 KB de la VRAM); los ocho niveles de la omikuji forzados.",
        ),
    ),
    dict(
        clave="snatcher",
        grupo="konami-disco",
        titulo="Snatcher",
        anio=1988,
        repo="https://github.com/antxiko/Snatcher-disassembly",
        web="https://antxiko.github.io/Snatcher-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 + sound cartridge &middot; three 720 KB disks &middot; RA004",
            es="Konami &middot; MSX2 + cartucho de sonido &middot; tres disquetes de 720 KB &middot; RA004",
        ),
        claim=dict(
            en="Hideo Kojima&rsquo;s cyberpunk adventure, its <b>three disks</b> taken apart: "
               "the loader, the engine, the script interpreter and the sound driver of its "
               "SCC+ cartridge. The story as a <b>map of its 251 scenes</b> (with a spoiler "
               "warning), 154 pictures <b>painted by the engine itself</b> and 45 tunes "
               "played by its own driver. Konami&rsquo;s <b>debugger</b> is still on disk 1.",
            es="La aventura ciberpunk de Hideo Kojima, sus <b>tres disquetes</b> desmontados: "
               "el cargador, el motor, el int&eacute;rprete del guion y el controlador de "
               "sonido de su cartucho SCC+. La historia como un <b>mapa de sus 251 "
               "escenas</b> (con aviso de destripes), 154 dibujos <b>pintados por el propio "
               "motor</b> y 45 m&uacute;sicas tocadas por su controlador. El "
               "<b>depurador</b> de Konami sigue en el disco 1.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(4320, i)} sectors &middot; rebuilds the three disks "
                          f"<b>byte for byte</b> &middot; 17 code modules, {cif(35104, i)} of "
                          f"code &middot; {cif(2195, i)} routines &middot; commented to "
                          f"<b>42.1%</b> &middot; the data formats byte by byte"),
            es=lambda i: (f"{cif(4320, i)} sectores &middot; rehace los tres discos "
                          f"<b>byte a byte</b> &middot; 17 m&oacute;dulos de c&oacute;digo, "
                          f"{cif(35104, i)} de c&oacute;digo &middot; {cif(2195, i)} rutinas "
                          f"&middot; comentado al <b>42,1 %</b> &middot; los formatos de los "
                          f"datos byte a byte"),
        ),
        nota=dict(
            en="The game run from the three disks by our own Z80, V9938 and SCC+; the "
               "pictures decompressed here match the engine pixel for pixel, and one of "
               "them matches openMSX byte for byte; for each tune, the bytes its driver reads.",
            es="El juego ejecutado desde los tres discos por nuestro propio Z80, V9938 y "
               "SCC+; los dibujos descomprimidos aqu&iacute; dan los mismos p&iacute;xeles "
               "que el motor, y uno, los mismos bytes que openMSX; de cada m&uacute;sica, "
               "los bytes que lee su controlador.",
        ),
    ),
    dict(
        clave="sdsnatcher",
        grupo="konami-disco",
        titulo="SD Snatcher",
        anio=1990,
        repo="https://github.com/antxiko/SDSnatcher-disassembly",
        web="https://antxiko.github.io/SDSnatcher-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 + SCC+ sound cartridge &middot; three 720 KB disks",
            es="Konami &middot; MSX2 + cartucho de sonido SCC+ &middot; tres disquetes de 720 KB",
        ),
        claim=dict(
            en="Snatcher retold as an <b>action RPG</b>: Gillian Seed walks Neo Kobe zone by zone and fights the "
               "Snatchers in turn-based battles, aiming the sight at the enemy. The <b>24 zones</b> painted from "
               "the disks, <b>66 enemies</b> in GIFs where the combat code plays a turn, its <b>floating-point "
               "interpreter</b> and its curves, the items, and 95 tunes played by its own driver.",
            es="Snatcher contado como un <b>RPG de acci&oacute;n</b>: Gillian Seed recorre Neo Kobe por zonas y "
               "pelea con los Snatcher en combates por turnos, apuntando la mira al enemigo. Las <b>24 zonas</b> "
               "pintadas desde los discos, <b>66 enemigos</b> en GIF donde el c&oacute;digo del combate juega un "
               "turno, su <b>int&eacute;rprete de coma flotante</b> y sus curvas, los objetos y 95 m&uacute;sicas "
               "tocadas por su propio controlador.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(4320, i)} sectors &middot; rebuilds the three disks <b>byte for byte</b> "
                          f"&middot; 71 code modules, {cif(87221, i)} of code &middot; {cif(5924, i)} routines "
                          f"&middot; commented to <b>66.9%</b> &middot; the copy protection explained"),
            es=lambda i: (f"{cif(4320, i)} sectores &middot; rehace los tres discos <b>byte a byte</b> "
                          f"&middot; 71 m&oacute;dulos de c&oacute;digo, {cif(87221, i)} de c&oacute;digo &middot; "
                          f"{cif(5924, i)} rutinas &middot; comentado al <b>66,9 %</b> &middot; la protecci&oacute;n "
                          f"anticopia explicada"),
        ),
        nota=dict(
            en="The game run from the three DMK dumps by our own Z80, V9938 and SCC+ with RAM; one zone checked "
               "against the running engine (the block sheet and the palette, the same bytes), and the 97 tunes "
               "that sound, the same writes as openMSX.",
            es="El juego ejecutado desde los tres volcados DMK por nuestro propio Z80, V9938 y SCC+ con RAM; una "
               "zona cotejada con el motor en marcha (la hoja de bloques y la paleta, los mismos bytes), y las 97 "
               "m&uacute;sicas que suenan, las mismas escrituras que openMSX.",
        ),
    ),
    dict(
        clave="f1spirit3d",
        grupo="konami-disco",
        titulo="F-1 Spirit 3D Special",
        anio=1988,
        repo="https://github.com/antxiko/F1Spirit3DSpecial-disassembly",
        web="https://antxiko.github.io/F1Spirit3DSpecial-disassembly/",
        meta=dict(
            en="Konami and Panasoft &middot; MSX2+ &middot; three 720 KB disks &middot; RA005 / SW-M007",
            es="Konami y Panasoft &middot; MSX2+ &middot; tres disquetes de 720 KB &middot; RA005 / SW-M007",
        ),
        claim=dict(
            en="Formula 1 seen from behind the car, on the <b>MSX2+</b>: the road bends because the "
               "game changes the V9958&rsquo;s horizontal scroll <b>on every line</b>. Its three disks "
               "taken apart, every tune <b>with MSX-MUSIC and without it</b>, every text, the video "
               "memory of each screen, and <b>BATTLE between two MSX</b> joined by a joystick cable, "
               "recorded by running two copies of the game at once.",
            es="La F&oacute;rmula 1 vista desde detr&aacute;s del coche, en <b>MSX2+</b>: la carretera "
               "se curva porque el juego cambia el desplazamiento horizontal del V9958 <b>en cada "
               "l&iacute;nea</b>. Sus tres disquetes desmontados, todas las m&uacute;sicas <b>con "
               "MSX-MUSIC y sin ella</b>, todos los textos, la memoria de v&iacute;deo de cada pantalla "
               "y el <b>BATTLE entre dos MSX</b> unidos por un cable de mando a mando, grabado corriendo "
               "dos copias del juego a la vez.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(4320, i)} sectors &middot; rebuilds the three disks "
                          f"<b>byte for byte</b> &middot; 19 modules, {cif(77378, i)} of code &middot; "
                          f"{cif(5011, i)} routines &middot; commented to <b>59.8%</b>"),
            es=lambda i: (f"{cif(4320, i)} sectores &middot; rehace los tres discos "
                          f"<b>byte a byte</b> &middot; 19 m&oacute;dulos, {cif(77378, i)} de "
                          f"c&oacute;digo &middot; {cif(5011, i)} rutinas &middot; comentado al "
                          f"<b>59,8 %</b>"),
        ),
        nota=dict(
            en="The game run from its disks by our own Z80 and V9958; the 20 tunes recorded from "
               "openMSX and checked frame by frame against the music program run here (0 frames "
               "different); the cable deduced from the protocol in the listing.",
            es="El juego ejecutado desde sus discos por nuestro propio Z80 y V9958; las 20 "
               "m&uacute;sicas grabadas de openMSX y cotejadas cuadro a cuadro con su programa de "
               "m&uacute;sica ejecutado aqu&iacute; (0 cuadros distintos); el cable, sacado del "
               "protocolo del listado.",
        ),
    ),
    dict(
        clave="kgc2",
        grupo="konami-disco",
        titulo="Konami Game Collection Vol. 2",
        anio=1988,
        repo="https://github.com/antxiko/KonamiGameCollection2-disassembly",
        web="https://antxiko.github.io/KonamiGameCollection2-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; one 720 KB disk &middot; RA007",
            es="Konami &middot; MSX &middot; un disquete de 720 KB &middot; RA007",
        ),
        claim=dict(
            en="Five Konami cartridges on one floppy: <b>Konami&rsquo;s Boxing, Konami&rsquo;s Tennis, "
               "Billiards, Hyper Olympic 1 and Hyper Sports 2</b>. Not copies of the ROMs: Konami rebuilt "
               "them to run in RAM, <b>switched off its own anti-copy traps</b>, turned Billiards into "
               "<b>Video Hustler</b> with a new menu and, with the SCC sound cartridge, loads new music "
               "for three of them.",
            es="Cinco cartuchos de Konami en un disquete: <b>Konami&rsquo;s Boxing, Konami&rsquo;s Tennis, "
               "Billiards, Hyper Olympic 1 e Hyper Sports 2</b>. No son copias de la ROM: Konami los "
               "volvi&oacute; a montar para que corran en RAM, <b>les quit&oacute; sus propias trampas "
               "anticopia</b>, convirti&oacute; Billiards en <b>Video Hustler</b> con un men&uacute; nuevo "
               "y, con el cartucho de sonido SCC, carga m&uacute;sica nueva para tres de ellos.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(1440, i)} sectors &middot; rebuilds the disk <b>byte for byte</b> "
                          f"&middot; 14 modules, {cif(54167, i)} of code &middot; every change against "
                          f"each cartridge explained &middot; commented to <b>40.3%</b>"),
            es=lambda i: (f"{cif(1440, i)} sectores &middot; rehace el disco <b>byte a byte</b> "
                          f"&middot; 14 m&oacute;dulos, {cif(54167, i)} de c&oacute;digo &middot; cada "
                          f"cambio contra cada cartucho, explicado &middot; comentado al <b>40,3 %</b>"),
        ),
        nota=dict(
            en="The loader run by our own Z80: the title and the menu match openMSX&rsquo;s video "
               "memory byte for byte; the 14 SCC tunes played by the disk&rsquo;s own driver, which "
               "writes the same as openMSX with the SCC+ (893, 835 and 436 writes).",
            es="El cargador ejecutado por nuestro propio Z80: el t&iacute;tulo y el men&uacute; dan "
               "los mismos bytes que la memoria de v&iacute;deo de openMSX; las 14 m&uacute;sicas SCC, "
               "tocadas por el motor del propio disco, que escribe lo mismo que openMSX con el SCC+ "
               "(893, 835 y 436 escrituras).",
        ),
    ),
    dict(
        clave="kgc1",
        grupo="konami-disco",
        titulo="Konami Game Collection Vol. 1",
        anio=1988,
        repo="https://github.com/antxiko/KonamiGameCollection1-disassembly",
        web="https://antxiko.github.io/KonamiGameCollection1-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; two 720 KB disks &middot; RA006",
            es="Konami &middot; MSX &middot; dos disquetes de 720 KB &middot; RA006",
        ),
        claim=dict(
            en="Two floppies. On the first, <b>Knightmare, Antarctic Adventure, Yie Ar Kung-Fu and Yie Ar "
               "Kung-Fu II</b>, rebuilt to run in RAM and with new music for the SCC sound cartridge. On the "
               "second, a <b>secret edition of King&rsquo;s Valley</b> with 60 stages, keywords (one of them "
               "hidden) and a <b>stage editor</b> that saves to the disk.",
            es="Dos disquetes. En el primero, <b>Knightmare, Antarctic Adventure, Yie Ar Kung-Fu y Yie Ar "
               "Kung-Fu II</b>, montados de nuevo para correr en RAM y con m&uacute;sica nueva para el cartucho "
               "de sonido SCC. En el segundo, una <b>edici&oacute;n secreta de King&rsquo;s Valley</b> de 60 "
               "fases, con claves (una de ellas escondida) y un <b>editor de fases</b> que guarda en el disco.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(2880, i)} sectors &middot; rebuilds both disks <b>byte for byte</b> "
                          f"&middot; 19 modules, {cif(82966, i)} of code &middot; every change against "
                          f"each cartridge explained &middot; commented to <b>40.0%</b>"),
            es=lambda i: (f"{cif(2880, i)} sectores &middot; rehace los dos discos <b>byte a byte</b> "
                          f"&middot; 19 m&oacute;dulos, {cif(82966, i)} de c&oacute;digo &middot; cada "
                          f"cambio contra cada cartucho, explicado &middot; comentado al <b>40,0 %</b>"),
        ),
        nota=dict(
            en="Both disks run by our own Z80 (the second with a small file BDOS): the title, the menu, the "
               "King&rsquo;s Valley title and the editor screens match openMSX&rsquo;s video memory byte for "
               "byte; the 16 SCC tunes played by the disk&rsquo;s own driver, which writes the same as "
               "openMSX with the SCC+.",
            es="Los dos discos ejecutados por nuestro propio Z80 (el segundo, con una BDOS de ficheros "
               "m&iacute;nima): el t&iacute;tulo, el men&uacute;, el t&iacute;tulo de King&rsquo;s Valley y "
               "las pantallas del editor dan los mismos bytes que la memoria de v&iacute;deo de openMSX; las "
               "16 m&uacute;sicas SCC, tocadas por el motor del propio disco, que escribe lo mismo que openMSX "
               "con el SCC+.",
        ),
    ),
    dict(
        clave="kgc3",
        grupo="konami-disco",
        titulo="Konami Game Collection Vol. 3",
        anio=1989,
        repo="https://github.com/antxiko/KonamiGameCollection3-disassembly",
        web="https://antxiko.github.io/KonamiGameCollection3-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 720 KB disk &middot; RA008",
            es="Konami &middot; MSX &middot; disquete de 720 KB &middot; RA008",
        ),
        claim=dict(
            en="Five Konami shoot&rsquo;em ups on one floppy: <b>TwinBee, Super Cobra, Sky Jaguar, Time Pilot and "
               "Nemesis</b>, rebuilt to run in RAM and with new music for the SCC sound cartridge. <b>Nemesis comes "
               "twice</b>: whole in the sound cartridge&rsquo;s RAM, or without the BIOS in 64 KB, reading each "
               "stage from the disk.",
            es="Cinco matamarcianos de Konami en un disquete: <b>TwinBee, Super Cobra, Sky Jaguar, Time Pilot y "
               "Nemesis</b>, montados de nuevo para correr en RAM y con m&uacute;sica nueva para el cartucho de "
               "sonido SCC. <b>Nemesis viene dos veces</b>: entero en la RAM del cartucho de sonido, o sin la BIOS "
               "en 64 KB, leyendo del disco lo de cada fase.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(1440, i)} sectors &middot; rebuilds the disk <b>byte for byte</b> "
                          f"&middot; 26 modules, {cif(103623, i)} of code &middot; every change against "
                          f"each cartridge explained &middot; commented to <b>34.5%</b>"),
            es=lambda i: (f"{cif(1440, i)} sectores &middot; rehace el disco <b>byte a byte</b> "
                          f"&middot; 26 m&oacute;dulos, {cif(103623, i)} de c&oacute;digo &middot; cada "
                          f"cambio contra cada cartucho, explicado &middot; comentado al <b>34,5 %</b>"),
        ),
        nota=dict(
            en="The loader run by our own Z80: the title and the menu match openMSX&rsquo;s video memory byte for "
               "byte; the 35 SCC tunes played by the disk&rsquo;s own driver, which writes the same as openMSX "
               "with the SCC+ (9,206 writes with Super Cobra).",
            es="El cargador ejecutado por nuestro propio Z80: el t&iacute;tulo y el men&uacute; dan los mismos "
               "bytes que la memoria de v&iacute;deo de openMSX; las 35 m&uacute;sicas SCC, tocadas por el motor "
               "del propio disco, que escribe lo mismo que openMSX con el SCC+ (9.206 escrituras con Super Cobra).",
        ),
    ),
    dict(
        clave="kgc4",
        grupo="konami-disco",
        titulo="Konami Game Collection Vol. 4",
        anio=1988,
        repo="https://github.com/antxiko/KonamiGameCollection4-disassembly",
        web="https://antxiko.github.io/KonamiGameCollection4-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 720 KB disk &middot; RA009",
            es="Konami &middot; MSX &middot; disquete de 720 KB &middot; RA009",
        ),
        claim=dict(
            en="Five Konami sports cartridges on one floppy: <b>Soccer, Ping Pong, Golf, Hyper Olympic 2 and Hyper "
               "Sports 3</b>, rebuilt to run in RAM and with new music for the SCC sound cartridge. <b>Soccer moves "
               "its whole memory</b> 2 KB down, and Golf loses its anti-copy trap.",
            es="Cinco cartuchos de deporte de Konami en un disquete: <b>Soccer, Ping Pong, Golf, Hyper Olympic 2 e "
               "Hyper Sports 3</b>, montados de nuevo para correr en RAM y con m&uacute;sica nueva para el cartucho "
               "de sonido SCC. <b>Soccer se muda de memoria</b> 2 KB m&aacute;s abajo, y Golf pierde su trampa "
               "anticopia.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(1440, i)} sectors &middot; rebuilds the disk <b>byte for byte</b> "
                          f"&middot; 14 modules, {cif(78867, i)} of code &middot; every change against "
                          f"each cartridge explained &middot; commented to <b>42.0%</b>"),
            es=lambda i: (f"{cif(1440, i)} sectores &middot; rehace el disco <b>byte a byte</b> "
                          f"&middot; 14 m&oacute;dulos, {cif(78867, i)} de c&oacute;digo &middot; cada "
                          f"cambio contra cada cartucho, explicado &middot; comentado al <b>42,0 %</b>"),
        ),
        nota=dict(
            en="The loader run by our own Z80: the title and the menu match openMSX&rsquo;s video memory byte for "
               "byte; the 13 SCC tunes played by the disk&rsquo;s own driver, which writes the same as openMSX "
               "with the SCC+ (4,416 writes with Soccer).",
            es="El cargador ejecutado por nuestro propio Z80: el t&iacute;tulo y el men&uacute; dan los mismos "
               "bytes que la memoria de v&iacute;deo de openMSX; las 13 m&uacute;sicas SCC, tocadas por el motor "
               "del propio disco, que escribe lo mismo que openMSX con el SCC+ (4.416 escrituras con Soccer).",
        ),
    ),
    dict(
        clave="kgcex",
        grupo="konami-disco",
        titulo="Konami Game Collection Extra",
        anio=1989,
        repo="https://github.com/antxiko/KonamiGameCollectionExtra-disassembly",
        web="https://antxiko.github.io/KonamiGameCollectionExtra-disassembly/",
        meta=dict(
            en="Konami &middot; MSX / MSX2 &middot; 720 KB disk &middot; 番外編",
            es="Konami &middot; MSX / MSX2 &middot; disquete de 720 KB &middot; 番外編",
        ),
        claim=dict(
            en="The last disk of the series: <b>Pippols, Hyper Rally and Road Fighter</b>, and <b>four new MSX2 "
               "mini-games</b> that never came out on cartridge: stealing mochi from a monk, catching noodles from "
               "two bamboo chutes, pairs with Konami cartridges and pieces in a row on an 18 x 18 board.",
            es="El &uacute;ltimo disco de la serie: <b>Pippols, Hyper Rally y Road Fighter</b>, y <b>cuatro minijuegos "
               "nuevos para MSX2</b> que no salieron en cartucho: robarle mochis a un monje, coger fideos de dos "
               "ca&ntilde;as de bamb&uacute;, parejas con cartuchos de Konami y fichas en raya en un tablero de 18 x 18.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(1440, i)} sectors &middot; rebuilds the disk <b>byte for byte</b> "
                          f"&middot; 24 modules, {cif(95677, i)} of code &middot; the four mini-games read "
                          f"and commented &middot; commented to <b>43.6%</b>"),
            es=lambda i: (f"{cif(1440, i)} sectores &middot; rehace el disco <b>byte a byte</b> "
                          f"&middot; 24 m&oacute;dulos, {cif(95677, i)} de c&oacute;digo &middot; los cuatro "
                          f"minijuegos le&iacute;dos y comentados &middot; comentado al <b>43,6 %</b>"),
        ),
        nota=dict(
            en="The loader run by our own Z80: the title and the four menus match openMSX pixel for pixel; the 22 "
               "SCC tunes played by the disk&rsquo;s own driver, which writes the same as openMSX with the SCC+ "
               "(9,993 writes with Tsururin Kun).",
            es="El cargador ejecutado por nuestro propio Z80: el t&iacute;tulo y los cuatro men&uacute;s, iguales "
               "p&iacute;xel a p&iacute;xel a openMSX; las 22 m&uacute;sicas SCC, tocadas por el motor del propio "
               "disco, que escribe lo mismo que openMSX con el SCC+ (9.993 escrituras con Tsururin Kun).",
        ),
    ),
    dict(
        clave="sparkie",
        grupo="konami-otros",
        titulo="Sparkie",
        anio=1983,
        repo="https://github.com/antxiko/Sparkie-disassembly",
        web="https://antxiko.github.io/Sparkie-disassembly/",
        meta=dict(
            en="Konami for Sony &middot; MSX &middot; 8 KB cartridge in page 0",
            es="Konami para Sony &middot; MSX &middot; cartucho de 8 KB en la p&aacute;gina 0",
        ),
        claim=dict(
            en="A spark that paints a maze blue while fire creatures chase it. Written "
               "for <b>page 0</b>, it never goes back to the BIOS; its Sony start-up screen "
               "is <b>made of its own code</b>, and the score <b>breaks past one million</b>.",
            es="Una chispa que pinta de azul un laberinto mientras la persiguen bichos de "
               "fuego. Escrito para la <b>p&aacute;gina 0</b>, no vuelve nunca a la BIOS; su "
               "pantalla de Sony est&aacute; <b>hecha de su propio c&oacute;digo</b>, y el "
               "marcador <b>se rompe al pasar del mill&oacute;n</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5039, i)} of code, {cif(3153, i)} of data "
                          f"&middot; {cif(393, i)} routines &middot; commented "
                          f"to <b>40.7%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5039, i)} de código, {cif(3153, i)} de datos "
                          f"&middot; {cif(393, i)} rutinas &middot; comentado "
                          f"al <b>40,7 %</b>"),
        ),
        nota=dict(
            en="The four mazes drawn from the ROM and checked against openMSX; the game "
               "played in GIF; the characters, the texts and the two tunes from its own "
               "engine, checked against openMSX.",
            es="Los cuatro laberintos dibujados desde la ROM y cotejados con openMSX; la "
               "partida jugada en GIF; los personajes, los textos y las dos músicas de su "
               "propio motor, cotejadas con openMSX.",
        ),
    ),
    dict(
        clave="junofirst",
        grupo="konami-otros",
        titulo="Juno First",
        anio=1983,
        repo="https://github.com/antxiko/JunoFirst-disassembly",
        web="https://antxiko.github.io/JunoFirst-disassembly/",
        meta=dict(
            en="Konami for Sony &middot; MSX &middot; 8 KB cartridge in page 0",
            es="Konami para Sony &middot; MSX &middot; cartucho de 8 KB en la p&aacute;gina 0",
        ),
        claim=dict(
            en="A shoot'em up on a field in perspective made of <b>screen letters</b>. "
               "Written for <b>page 0</b>, without the BIOS; its tables sit <b>behind "
               "the call</b> that reads them, and its random numbers are the bytes of "
               "its own interrupt.",
            es="Un matamarcianos sobre un campo en perspectiva hecho de <b>letras</b>. "
               "Escrito para la <b>p&aacute;gina 0</b>, sin la BIOS; sus tablas van "
               "<b>detr&aacute;s del call</b> que las lee, y su azar son los bytes de su "
               "propia interrupci&oacute;n.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5627, i)} of code, {cif(2565, i)} of data "
                          f"&middot; {cif(359, i)} routines &middot; commented "
                          f"to <b>41.8%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5627, i)} de código, {cif(2565, i)} de datos "
                          f"&middot; {cif(359, i)} rutinas &middot; comentado "
                          f"al <b>41,8 %</b>"),
        ),
        nota=dict(
            en="The waves, the capsule and its astronaut, the WARP and the special wave "
               "played in GIF; the sprites and the screens from the cartridge, checked "
               "against openMSX; four tunes from its own engine, checked against openMSX.",
            es="Las oleadas, la cápsula y su astronauta, el WARP y la oleada especial "
               "jugados en GIF; los sprites y las pantallas desde el cartucho, cotejados "
               "con openMSX; cuatro músicas de su propio motor, cotejadas con openMSX.",
        ),
    ),
    dict(
        clave="crazytrain",
        grupo="konami-otros",
        titulo="Crazy Train",
        anio=1983,
        repo="https://github.com/antxiko/CrazyTrain-disassembly",
        web="https://antxiko.github.io/CrazyTrain-disassembly/",
        meta=dict(
            en="Konami for Sony &middot; MSX &middot; 8 KB cartridge in page 0",
            es="Konami para Sony &middot; MSX &middot; cartucho de 8 KB en la p&aacute;gina 0",
        ),
        claim=dict(
            en="A <b>sliding-tile puzzle</b> with a train on top: you push the tiles, "
               "the train runs by itself. Written for <b>page 0</b>, without the BIOS; "
               "each train carries <b>its own code in RAM</b>, which rewrites itself to "
               "read its script.",
            es="Un <b>puzle de piezas deslizantes</b> con un tren encima: t&uacute; "
               "empujas las piezas y el tren va solo. Escrito para la <b>p&aacute;gina "
               "0</b>, sin la BIOS; cada tren lleva <b>su propio c&oacute;digo en la "
               "RAM</b>, que se reescribe para leer su guion.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(4423, i)} of code, {cif(3769, i)} of data "
                          f"&middot; {cif(280, i)} routines &middot; commented "
                          f"to <b>42.2%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(4423, i)} de código, {cif(3769, i)} de datos "
                          f"&middot; {cif(280, i)} rutinas &middot; comentado "
                          f"al <b>42,2 %</b>"),
        ),
        nota=dict(
            en="The pushes, the stations, the black trains, the crashes and the cleared "
               "stage played in GIF; the first eight boards from the ROM, checked dot by "
               "dot against openMSX; three tunes and a chime from its own engine, checked "
               "against openMSX; four bugs, measured.",
            es="Los empujones, las estaciones, los trenes negros, los choques y la fase "
               "superada jugados en GIF; los ocho primeros tableros desde la ROM, "
               "cotejados punto a punto con openMSX; tres músicas y una campanilla de su "
               "propio motor, cotejadas con openMSX; cuatro fallos, medidos.",
        ),
    ),
    dict(
        clave="pooyan",
        grupo="konami-otros",
        titulo="Konami's Pooyan",
        anio=1985,
        repo="https://github.com/antxiko/Pooyan-disassembly",
        web="https://antxiko.github.io/Pooyan-disassembly/",
        meta=dict(
            en="Konami for Hudson Soft &middot; MSX &middot; 16 KB Bee Card",
            es="Konami para Hudson Soft &middot; MSX &middot; Bee Card de 16 KB",
        ),
        claim=dict(
            en="Mother pig in a basket against the <b>balloon wolves</b>. It came on a "
               "Hudson <b>Bee Card</b>, not a cartridge; it leans on the BIOS, and its "
               "main loop <b>never waits for the frame</b>: 3 to 5 turns per frame, "
               "measured in openMSX.",
            es="La madre cerdita en su cesta contra los <b>lobos de los globos</b>. "
               "Sali&oacute; en una <b>Bee Card</b> de Hudson, no en cartucho; se apoya "
               "en la BIOS, y su bucle <b>nunca espera al cuadro</b>: de 3 a 5 vueltas "
               "por cuadro, medidas en openMSX.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(6240, i)} of code, {cif(10144, i)} of data "
                          f"&middot; {cif(342, i)} routines &middot; commented "
                          f"to <b>42.7%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(6240, i)} de código, {cif(10144, i)} de datos "
                          f"&middot; {cif(342, i)} rutinas &middot; comentado "
                          f"al <b>42,7 %</b>"),
        ),
        nota=dict(
            en="The even, odd and bonus rounds, the magenta wolf, the ladder, the stone "
               "and the boulder played in GIF; the logo and the two screens from the ROM, "
               "checked dot by dot against openMSX; seven tunes from its own engine, "
               "identical to openMSX frame by frame; the bugs, measured.",
            es="Las rondas pares, las impares y la de bonus, el lobo magenta, la "
               "escalera, la piedra y la roca jugados en GIF; el logotipo y las dos "
               "pantallas desde la ROM, cotejados punto a punto con openMSX; siete "
               "músicas de su propio motor, idénticas a openMSX cuadro a cuadro; los "
               "fallos, medidos.",
        ),
    ),
    dict(
        clave="kingsvalley2",
        grupo="konami",
        titulo="King's Valley II",
        anio=1988,
        repo="https://github.com/antxiko/KingsValley2-disassembly",
        web="https://antxiko.github.io/KingsValley2-disassembly/",
        meta=dict(
            en="Konami &middot; MSX and MSX2 &middot; two 128 KB MegaROMs with SCC &middot; "
               "RC-760 and RC-761",
            es="Konami &middot; MSX y MSX2 &middot; dos MegaROM de 128 KB con SCC &middot; "
               "RC-760 y RC-761",
        ),
        claim=dict(
            en="<b>King&rsquo;s Valley II</b>, <i>The Seal of El Giza</i>, on <b>both "
               "cartridges</b>, MSX and MSX2, in a single listing: six pyramids and "
               "<b>60 stages</b>, a <b>stage editor</b> that saves to tape, disk or the "
               "Game Master 2, the passwords <b>FESTIVAL</b> and <b>TRYAGAIN</b> and two "
               "hidden minigames.",
            es="<b>King&rsquo;s Valley II</b>, <i>El sello de El Giza</i>, en sus <b>dos "
               "cartuchos</b>, MSX y MSX2, en un mismo listado: seis pirámides y <b>60 "
               "fases</b>, un <b>editor de fases</b> que graba en cinta, disco o el Game "
               "Master 2, las contraseñas <b>FESTIVAL</b> y <b>TRYAGAIN</b> y dos "
               "minijuegos escondidos.",
        ),
        datos=dict(
            en=lambda i: (f"2 &times; {cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; both reassemble <b>byte for byte</b> &middot; MSX "
                          f"{cif(2194, i)} routines, commented to <b>40.0%</b> &middot; "
                          f"MSX2 {cif(2234, i)} routines, commented to <b>40.2%</b>"),
            es=lambda i: (f"2 &times; {cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; los dos reensamblan <b>byte a byte</b> &middot; MSX "
                          f"{cif(2194, i)} rutinas, comentado al <b>40,0 %</b> &middot; "
                          f"MSX2 {cif(2234, i)} rutinas, comentado al <b>40,2 %</b>"),
        ),
        nota=dict(
            en="The maps of the 60 stages and their 154 screens, Vick with each tool, the enemies, "
               "the demos and the ending drawn by running the cartridge, and 16 PSG and "
               "SCC tunes from its own engine, all checked against openMSX.",
            es="Los mapas de las 60 fases y sus 154 pantallas, Vick con cada herramienta, "
               "los enemigos, las demostraciones y el final pintados ejecutando el "
               "cartucho, y 16 músicas de PSG y SCC de su propio motor, todo cotejado con "
               "openMSX.",
        ),
    ),
    dict(
        clave="parodius",
        grupo="konami",
        titulo="Parodius",
        anio=1988,
        repo="https://github.com/antxiko/Parodius-disassembly",
        web="https://antxiko.github.io/Parodius-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 128 KB MegaROM with SCC &middot; RC-759",
            es="Konami &middot; MSX &middot; MegaROM de 128 KB con SCC &middot; RC-759",
        ),
        claim=dict(
            en="Konami's <b>Parodius</b> for MSX: Tako the octopus and four more "
               "characters, six stages and <b>three secret ones</b>, explosions "
               "that shout in kana, <b>words to type in the pause</b> and the game "
               "saved on the <b>Game Master 2</b>.",
            es="El <b>Parodius</b> de Konami para MSX: Tako el pulpo y cuatro "
               "personajes más, seis fases y <b>tres secretas</b>, explosiones que "
               "gritan en kana, <b>palabras que se teclean en la pausa</b> y la "
               "partida grabada en el <b>Game Master 2</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(35953, i)} of code, {cif(95119, i)} of data "
                          f"&middot; {cif(2385, i)} routines &middot; commented "
                          f"to <b>40.1%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(35953, i)} de código, {cif(95119, i)} de datos "
                          f"&middot; {cif(2385, i)} rutinas &middot; comentado "
                          f"al <b>40,1 %</b>"),
        ),
        nota=dict(
            en="Every stage map, the five characters with all their weapons, the "
               "bosses, the enemies, the intro and the ending drawn from the ROM, "
               "and 18 PSG and SCC tunes from its own engine, all checked against "
               "openMSX.",
            es="Los mapas de todas las fases, los cinco personajes con todas sus "
               "armas, los jefes, los enemigos, la presentación y el final dibujados "
               "desde la ROM, y 18 músicas de PSG y SCC de su propio motor, todo "
               "cotejado con openMSX.",
        ),
    ),
    dict(
        clave="nemesis3",
        grupo="konami",
        titulo="Nemesis 3 - The Eve of Destruction",
        anio=1988,
        repo="https://github.com/antxiko/Nemesis3-disassembly",
        web="https://antxiko.github.io/Nemesis3-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 256 KB MegaROM with SCC &middot; RC-764",
            es="Konami &middot; MSX &middot; MegaROM de 256 KB con SCC &middot; RC-764",
        ),
        claim=dict(
            en="Konami's <b>Nemesis 3</b>: eleven stages, but the last two only "
               "open with <b>three secret maps</b>, four ships with their own "
               "weapon bars, a <b>secret weapon</b> that unlocks the rest and four "
               "<b>pause passwords</b> the game hints at with letters hidden.",
            es="El <b>Nemesis 3</b> de Konami: once fases, pero las dos últimas solo "
               "se abren con <b>tres mapas secretos</b>, cuatro naves con su propia "
               "barra de armas, un <b>arma secreta</b> que desbloquea el resto y "
               "cuatro <b>claves de la pausa</b> que el juego da con letras tapadas.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(62318, i)} of code, {cif(199826, i)} of data "
                          f"&middot; {cif(4162, i)} routines &middot; commented "
                          f"to <b>41.3%</b>"),
            es=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(62318, i)} de código, {cif(199826, i)} de datos "
                          f"&middot; {cif(4162, i)} rutinas &middot; comentado "
                          f"al <b>41,3 %</b>"),
        ),
        nota=dict(
            en="Every stage route drawn from the ROM, the four ships with every "
               "weapon firing, the enemies, the bosses, the story and the ending "
               "animated, and 26 PSG and SCC tunes from its own engine, all checked "
               "against openMSX.",
            es="Cada recorrido dibujado desde la ROM, las cuatro naves con todas sus "
               "armas disparando, los enemigos, los jefes, la historia y el final "
               "animados, y 26 músicas de PSG y SCC de su propio motor, todo "
               "cotejado con openMSX.",
        ),
    ),
    dict(
        clave="majutsushi",
        grupo="konami",
        titulo="Hai no Majutsushi - Mahjong 2",
        anio=1989,
        repo="https://github.com/antxiko/Majutsushi-disassembly",
        web="https://antxiko.github.io/Majutsushi-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; 128 KB MegaROM with a DAC &middot; RC-765",
            es="Konami &middot; MSX2 &middot; MegaROM de 128 KB con DAC &middot; RC-765",
        ),
        claim=dict(
            en="Konami's <b>Japanese mahjong</b> for four, against eight of its own "
               "characters whose <b>playing style drifts</b> with the hands you win; "
               "its <b>yaku measured by running its own code</b> and eight digital "
               "voices decoded from the ROM.",
            es="El <b>mahjong japonés</b> de Konami para cuatro, contra ocho de sus "
               "propios personajes cuyo <b>estilo de juego se desplaza</b> con las "
               "manos que ganas; sus <b>yaku medidos ejecutando su propio código</b> "
               "y ocho voces digitales decodificadas de la ROM.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(39774, i)} of code, {cif(91298, i)} of data "
                          f"&middot; {cif(2450, i)} routines &middot; commented "
                          f"to <b>25.9%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(39774, i)} de código, {cif(91298, i)} de datos "
                          f"&middot; {cif(2450, i)} rutinas &middot; comentado "
                          f"al <b>25,9 %</b>"),
        ),
        nota=dict(
            en="The screens in order, the eight characters with their seven style "
               "counters, the ten rules, every yaku code and the eight voices as "
               "audio; the pictures are openMSX screenshots.",
            es="Las pantallas en orden, los ocho personajes con sus siete contadores "
               "de estilo, las diez reglas, cada código de yaku y las ocho voces en "
               "audio; las imágenes son capturas de openMSX.",
        ),
    ),
    dict(
        clave="contra",
        grupo="konami",
        titulo="Contra",
        anio=1989,
        repo="https://github.com/antxiko/Contra-disassembly",
        web="https://antxiko.github.io/Contra-disassembly/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; 128 KB MegaROM with SCC &middot; RC-762",
            es="Konami &middot; MSX2 &middot; MegaROM de 128 KB con SCC &middot; RC-762",
        ),
        claim=dict(
            en="Konami's <b>Contra</b> for MSX2: nineteen stages that go <b>screen "
               "by screen</b>, four <b>3D bases</b> with the route to their core, a "
               "weapon menu opened by a capsule, <b>a stage the game always skips</b> "
               "and the game saved on the <b>Game Master 2</b>.",
            es="El <b>Contra</b> de Konami para MSX2: diecinueve fases que van <b>por "
               "pantallas</b>, cuatro <b>bases en 3D</b> con la ruta hasta su núcleo, "
               "un menú de armas que abre una cápsula, <b>una fase que el juego se "
               "salta siempre</b> y la partida grabada en el <b>Game Master 2</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(25069, i)} of code, {cif(106003, i)} of data "
                          f"&middot; {cif(1487, i)} routines &middot; commented "
                          f"to <b>40.9%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(25069, i)} de código, {cif(106003, i)} de datos "
                          f"&middot; {cif(1487, i)} rutinas &middot; comentado "
                          f"al <b>40,9 %</b>"),
        ),
        nota=dict(
            en="Every stage map, the route of the four bases, the player with every "
               "weapon, the enemies, the bosses, the demos and the ending drawn by "
               "the cartridge itself, and 11 PSG and SCC tunes from its own engine, "
               "all checked against openMSX.",
            es="Los mapas de todas las fases, la ruta de las cuatro bases, el "
               "jugador con todas sus armas, los enemigos, los jefes, las "
               "demostraciones y el final pintados por el propio cartucho, y 11 "
               "músicas de PSG y SCC de su propio motor, todo cotejado con openMSX.",
        ),
    ),
    dict(
        clave="salamander",
        grupo="konami",
        titulo="Salamander - Operation X",
        anio=1987,
        repo="https://github.com/antxiko/Salamander-disassembly",
        web="https://antxiko.github.io/Salamander-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 128 KB MegaROM with SCC &middot; RC-758",
            es="Konami &middot; MSX &middot; MegaROM de 128 KB con SCC &middot; RC-758",
        ),
        claim=dict(
            en="Konami's <b>Salamander</b> for MSX: seven stages whose routes "
               "turn, a <b>planet you choose</b>, eight bosses and a stage 7, "
               "<b>OPERATION X</b>, that only exists with <b>Nemesis 2</b> in the "
               "other slot.",
            es="El <b>Salamander</b> de Konami para MSX: siete fases cuyo recorrido "
               "da la vuelta, un <b>planeta a elegir</b>, ocho jefes y una fase 7, "
               "<b>OPERATION X</b>, que solo existe con <b>Nemesis 2</b> en la otra "
               "ranura.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(52996, i)} of code, {cif(78076, i)} of data "
                          f"&middot; {cif(3429, i)} routines &middot; commented "
                          f"to <b>44.6%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(52996, i)} de código, {cif(78076, i)} de datos "
                          f"&middot; {cif(3429, i)} rutinas &middot; comentado "
                          f"al <b>44,6 %</b>"),
        ),
        nota=dict(
            en="The whole route of each stage, the ship, the enemies, the eight "
               "bosses, the intro and both endings drawn from the ROM and 20 PSG "
               "and SCC tunes from its own engine, all checked against openMSX.",
            es="El recorrido entero de cada fase, la nave, los enemigos, los ocho "
               "jefes, la presentación y los dos finales dibujados desde la ROM y "
               "20 músicas de PSG y SCC de su propio motor, todo cotejado con "
               "openMSX.",
        ),
    ),
    dict(
        clave="goonies",
        grupo="konami",
        titulo="The Goonies",
        anio=1986,
        repo="https://github.com/antxiko/Goonies-disassembly",
        web="https://antxiko.github.io/Goonies-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 32 KB cartridge &middot; RC-734",
            es="Konami &middot; MSX &middot; cartucho de 32 KB &middot; RC-734",
        ),
        claim=dict(
            en="<b>A hundred rooms and not one repeats</b>, in 32 KB, and none "
               "of them is drawn: each room is eighty bytes pointing at 8x4 "
               "tile blocks, and those blocks <b>share tails</b> and can be "
               "asked for mirrored. And the name of each round <b>is its own "
               "password</b>: the very bytes that paint the caption are the "
               "ones you type to get there.",
            es="<b>Cien salas y ninguna se repite</b>, en 32 KB, y ni una está "
               "dibujada: cada sala son ochenta bytes que apuntan a bloques de "
               "8x4 casillas, y esos bloques <b>comparten cola</b> y se piden "
               "espejados. Y el nombre de cada ronda <b>es a la vez su "
               "contraseña</b>: los mismos bytes que pintan el rótulo son los "
               "que se teclean para llegar allí.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(17422, i)} of code, {cif(15346, i)} of data "
                          f"&middot; {cif(1176, i)} routines &middot; commented "
                          f"to <b>36.9%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(17422, i)} de código, {cif(15346, i)} de datos "
                          f"&middot; {cif(1176, i)} rutinas &middot; comentado "
                          f"al <b>36,9 %</b>"),
        ),
        nota=dict(
            en="All <b>one hundred rooms</b> drawn from the ROM, and "
               "<b>64,000 tiles in 2,983 bytes</b>.",
            es="Las <b>cien salas</b> dibujadas desde la ROM, y <b>64.000 "
               "casillas en 2.983 bytes</b>.",
        ),
    ),
    dict(
        clave="cabbagepatch",
        grupo="konami",
        titulo="Cabbage Patch Kids",
        anio=1984,
        repo="https://github.com/antxiko/CabbagePatchKids-disassembly",
        web="https://antxiko.github.io/CabbagePatchKids-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-716",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-716",
        ),
        claim=dict(
            en="Before you play, it asks you two things: <b>which kid you want "
               "and what it is called</b> &mdash; ten letters that come out of "
               "the factory saying ANNA LEE, written in next to the three lives. "
               "It is another Konami cartridge recompiled, and it still carries "
               "<b>439 bytes of that game's scenery that nothing here reads</b>.",
            es="Antes de jugar te hace dos preguntas: <b>qué muñeco quieres y "
               "cómo se llama</b> &mdash;diez letras que de fábrica dicen ANNA "
               "LEE, escritas junto a las tres vidas&mdash;. Es otro cartucho de "
               "Konami recompilado, y todavía arrastra <b>439 bytes de decorado "
               "suyo que aquí no lee nadie</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(7981, i)} of code, {cif(8403, i)} of data "
                          f"&middot; {cif(562, i)} routines &middot; commented "
                          f"to <b>24.5%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(7981, i)} de código, {cif(8403, i)} de datos "
                          f"&middot; {cif(562, i)} rutinas &middot; comentado "
                          f"al <b>24,5 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="higemaru",
        grupo="capcom",
        titulo="Higemaru Makaijima",
        anio=1987,
        repo="https://github.com/antxiko/HigemaruMakaijima-disassembly",
        web="https://antxiko.github.io/HigemaruMakaijima-disassembly/",
        meta=dict(
            en="Capcom &middot; MSX2 &middot; 128 KB MegaROM (ASCII 16 KB)",
            es="Capcom &middot; MSX2 &middot; MegaROM de 128 KB (ASCII de 16 KB)",
        ),
        claim=dict(
            en="Higemaru sails a sea of <b>seven islands</b> after Captain Beard&rsquo;s treasure, throwing "
               "barrels at their bosses. The sea, the islands, the hidden island and the pirate ships painted "
               "from the ROM and identical to what the game builds, the <b>ten bosses</b> and the enemies played "
               "in GIF, 17 tunes from its own engine, the 25 messages translated, and the secrets: the "
               "<b>earthquake</b> that raises a new island, the <b>STOP + SELECT</b> reset and the two endings.",
            es="Higemaru navega un mar de <b>siete islas</b> tras el tesoro del capit&aacute;n Beard, lanzando "
               "barriles a sus jefes. El mar, las islas, la isla escondida y los barcos piratas pintados desde la "
               "ROM e id&eacute;nticos a lo que monta el juego, los <b>diez jefes</b> y los enemigos jugados en "
               "GIF, 17 m&uacute;sicas de su propio motor, los 25 mensajes traducidos y los secretos: el "
               "<b>temblor</b> que hace salir una isla nueva, el reinicio de <b>STOP + SELECT</b> y los dos "
               "finales.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(28706, i)} of code, {cif(102366, i)} of data "
                          f"&middot; {cif(1811, i)} routines &middot; commented "
                          f"to <b>44.8%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(28706, i)} de c&oacute;digo, {cif(102366, i)} de datos "
                          f"&middot; {cif(1811, i)} rutinas &middot; comentado "
                          f"al <b>44,8 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; 16 of the 17 tunes give the same PSG writes as openMSX on "
               "every frame.",
            es="El cartucho ejecutado por nuestro propio emulador; 16 de las 17 m&uacute;sicas dan las mismas "
               "escrituras al PSG que openMSX en todos los cuadros.",
        ),
    ),
    dict(
        clave="malaya",
        grupo="pony-canyon",
        titulo="Malaya no Hihou",
        anio=1988,
        repo="https://github.com/antxiko/MalayaNoHihou-disassembly",
        web="https://antxiko.github.io/MalayaNoHihou-disassembly/",
        meta=dict(
            en="Pony Canyon &middot; MSX2 &middot; 128 KB MegaROM (ASCII 16 KB)",
            es="Pony Canyon &middot; MSX2 &middot; MegaROM de 128 KB (ASCII de 16 KB)",
        ),
        claim=dict(
            en="An adventurer, a magic sword and a cursed temple on top of the mountain: <b>the treasure of "
               "Malaya</b>. The 484 screens of the world built by the game&rsquo;s own routines, the enemies and "
               "bosses played in GIF, its 10 songs identical to openMSX frame by frame, the 92 messages and the "
               "ending translated, every graphic in the ROM, and the secrets: the <b>DEBUG</b> password, the music "
               "test and a hidden <b>screen selector</b>.",
            es="Un aventurero, una espada m&aacute;gica y un templo maldito en lo alto de la monta&ntilde;a: "
               "<b>el tesoro de Malaya</b>. Las 484 pantallas del mundo montadas por las propias rutinas del juego, "
               "los enemigos y jefes jugados en GIF, sus 10 canciones id&eacute;nticas a openMSX cuadro a cuadro, "
               "los 92 mensajes y el final traducidos, todos los gr&aacute;ficos de la ROM y los secretos: la "
               "contrase&ntilde;a <b>DEBUG</b>, la prueba de m&uacute;sicas y un <b>selector de pantallas</b> "
               "escondido.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(24727, i)} of code, {cif(106345, i)} of data "
                          f"&middot; {cif(1618, i)} routines &middot; commented "
                          f"to <b>40.7%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(24727, i)} de c&oacute;digo, {cif(106345, i)} de datos "
                          f"&middot; {cif(1618, i)} rutinas &middot; comentado "
                          f"al <b>40,7 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; its screens and its 10 songs match openMSX.",
            es="El cartucho ejecutado por nuestro propio emulador; sus pantallas y sus 10 canciones coinciden con "
               "openMSX.",
        ),
    ),
    dict(
        clave="crusader",
        grupo="pony-canyon",
        titulo="Crusader",
        anio=1985,
        repo="https://github.com/antxiko/Crusader-disassembly",
        web="https://antxiko.github.io/Crusader-disassembly/",
        meta=dict(
            en="Pony Canyon (written by Compile) &middot; MSX &middot; 32 KB cartridge",
            es="Pony Canyon (escrito por Compile) &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en="A knight with a sword crosses seven four-floor scenes to rescue a princess carried off by a demon. "
               "Every scene played by the cartridge in GIF and decoded whole from the ROM, each enemy in its own GIF, "
               "its 11 tunes identical to openMSX, all 122 sprite drawings with who loads them, an unused eighth "
               "scene map, and the secrets: a <b>TEST MODE</b> opened with <b>A, O and W</b>, "
               "the programmer&rsquo;s initials, a sound test, a scene selector and a good ending that never "
               "returns.",
            es="Un caballero con espada cruza siete escenas de cuatro pisos para rescatar a una princesa que se ha "
               "llevado un demonio. Cada escena jugada por el cartucho en GIF y descodificada entera de la ROM, cada "
               "enemigo en su GIF, sus 11 m&uacute;sicas id&eacute;nticas a openMSX, los 122 dibujos de sprite con "
               "qui&eacute;n los carga, un octavo mapa de escena sin uso, y los secretos: un <b>TEST MODE</b> "
               "que se abre con <b>A, O y W</b>, las iniciales del programador, una prueba de sonido, un selector de "
               "escena y un final bueno que no vuelve.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(18519, i)} of code, {cif(14249, i)} of data "
                          f"&middot; {cif(977, i)} routines &middot; commented "
                          f"to <b>43.6%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(18519, i)} de c&oacute;digo, {cif(14249, i)} de datos "
                          f"&middot; {cif(977, i)} rutinas &middot; comentado "
                          f"al <b>43,6 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; its title, prologue and 11 tunes match openMSX.",
            es="El cartucho ejecutado por nuestro propio emulador; su t&iacute;tulo, su pr&oacute;logo y sus 11 "
               "m&uacute;sicas coinciden con openMSX.",
        ),
    ),
    dict(
        clave="koronisrift",
        grupo="pony-canyon",
        titulo="Koronis Rift",
        anio=1987,
        repo="https://github.com/antxiko/KoronisRift-disassembly",
        web="https://antxiko.github.io/KoronisRift-disassembly/",
        meta=dict(
            en="Pony Canyon (Lucasfilm Games / Activision, converted by Mr Micro) &middot; MSX2 &middot; 256 KB "
               "MegaROM (ASCII 16 KB)",
            es="Pony Canyon (Lucasfilm Games / Activision, conversi&oacute;n de Mr Micro) &middot; MSX2 &middot; "
               "MegaROM de 256 KB (ASCII de 16 KB)",
        ),
        claim=dict(
            en="An explorer in the rifts of Koronis loots the modules of abandoned hulks while the guardian saucers "
               "shoot at him. A CP/M program ported from the Amstrad CPC, served by a fake BDOS on the cartridge. The "
               "<b>3D fractal landscape</b> transcribed routine by routine and drawn from the ROM exactly as the game "
               "draws it, the 20 rifts with the messages hidden in their rock (<b>SEE LABYRINTH</b>), the 41 hulk "
               "shapes, the music identical to openMSX and a <b>HiSoft debugger</b> forgotten inside the ROM.",
            es="Un explorador en los rifts de Koronis saquea los m&oacute;dulos de los cascos abandonados mientras "
               "los platillos guardianes le disparan. Un programa de CP/M tra&iacute;do del Amstrad CPC, servido por "
               "un BDOS de pega desde el cartucho. El <b>paisaje fractal en 3D</b> transcrito rutina a rutina y "
               "dibujado desde la ROM igual que en el juego, los 20 rifts con los mensajes escondidos en su roca "
               "(<b>SEE LABYRINTH</b>), las 41 formas de los cascos, la m&uacute;sica id&eacute;ntica a openMSX y "
               "un <b>depurador de HiSoft</b> olvidado dentro de la ROM.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(24068, i)} of code, {cif(238076, i)} of data "
                          f"&middot; {cif(1281, i)} routines &middot; commented "
                          f"to <b>41.3%</b>"),
            es=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(24068, i)} de c&oacute;digo, {cif(238076, i)} de datos "
                          f"&middot; {cif(1281, i)} rutinas &middot; comentado "
                          f"al <b>41,3 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; its landscape gives 0 different bytes and its 3 songs match "
               "openMSX.",
            es="El cartucho ejecutado por nuestro propio emulador; su paisaje da 0 bytes distintos y sus 3 canciones "
               "coinciden con openMSX.",
        ),
    ),
    dict(
        clave="cagliostro",
        grupo="toho",
        titulo="Lupin III - Cagliostro no Shiro",
        anio=1987,
        repo="https://github.com/antxiko/LupinCagliostro-disassembly",
        web="https://antxiko.github.io/LupinCagliostro-disassembly/",
        meta=dict(
            en="Toho &middot; MSX2 &middot; 128 KB MegaROM (ASCII 8 KB)",
            es="Toho &middot; MSX2 &middot; MegaROM de 128 KB (ASCII de 8 KB)",
        ),
        claim=dict(
            en="Lupin breaks into Cagliostro&rsquo;s castle to rescue Clarisse: seven stages, from the castle to "
               "the clock tower, with the Count waiting at the top. The 7 stages built room by room by the "
               "game&rsquo;s own routines, its enemies, the Count and Clarisse played in GIF, the 8 songs identical "
               "to openMSX frame by frame, the texts and the French ending translated, every graphic in the ROM, and "
               "the secrets: the <b>AHO</b> and <b>BAKA</b> passwords that reboot the computer, the one that makes "
               "Lupin invincible and how every password is made.",
            es="Lupin entra en el castillo de Cagliostro a rescatar a Clarisse: siete fases, del castillo a la torre "
               "del reloj, con el Conde esperando arriba. Las 7 fases montadas habitaci&oacute;n a habitaci&oacute;n "
               "por las propias rutinas del juego, sus enemigos, el Conde y Clarisse jugados en GIF, las 8 "
               "m&uacute;sicas id&eacute;nticas a openMSX cuadro a cuadro, los textos y el final en franc&eacute;s "
               "traducidos, todos los gr&aacute;ficos de la ROM y los secretos: las contrase&ntilde;as <b>AHO</b> y "
               "<b>BAKA</b> que reinician el ordenador, la que hace invencible a Lupin y c&oacute;mo se fabrica cada "
               "contrase&ntilde;a.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(23395, i)} of code, {cif(107677, i)} of data "
                          f"&middot; {cif(1410, i)} routines &middot; commented "
                          f"to <b>44.2%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(23395, i)} de c&oacute;digo, {cif(107677, i)} de datos "
                          f"&middot; {cif(1410, i)} rutinas &middot; comentado "
                          f"al <b>44,2 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; its first room is byte for byte the game&rsquo;s VRAM and its "
               "8 songs match openMSX.",
            es="El cartucho ejecutado por nuestro propio emulador; su primera habitaci&oacute;n es byte a byte la VRAM "
               "del juego y sus 8 m&uacute;sicas coinciden con openMSX.",
        ),
    ),
    dict(
        clave="bosconian",
        grupo="namcot",
        titulo="Bosconian",
        anio=1984,
        repo="https://github.com/antxiko/Bosconian-disassembly",
        web="https://antxiko.github.io/Bosconian-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX &middot; 16 KB cartridge",
            es="Namcot &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="Namco&rsquo;s 1981 arcade space shooter on the MSX: a ship flying in eight directions through a "
               "wrap-around space, breaking green six-cannon stations among mines, asteroids, missiles, formations "
               "and a spy. The <b>eight maps</b> drawn at full size from the ROM, games played in GIF by an automatic "
               "pilot on our own emulator, the four tunes from its own engine and the digitised <b>BLAST OFF</b> "
               "voice, the five conditions, and the secrets: a <b>round bonus</b> that never runs, frame-by-frame "
               "play in the pause and RED!! for taking too long.",
            es="La recreativa de Namco de 1981 en MSX: una nave que vuela en ocho direcciones por un espacio que da "
               "la vuelta, rompiendo estaciones verdes de seis ca&ntilde;ones entre minas, asteroides, misiles, "
               "formaciones y un esp&iacute;a. Los <b>ocho mapas</b> dibujados a tama&ntilde;o real desde la ROM, "
               "partidas jugadas en GIF por un piloto autom&aacute;tico en nuestro emulador, las cuatro "
               "m&uacute;sicas de su propio motor y la <b>voz digitalizada</b> de BLAST OFF, las cinco condiciones "
               "y los secretos: una <b>bonificaci&oacute;n de ronda</b> que nunca se ejecuta, el cuadro a cuadro de "
               "la pausa y el RED!! por tardar.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(7203, i)} of code, {cif(9181, i)} of data "
                          f"&middot; {cif(440, i)} routines &middot; commented "
                          f"to <b>40.6%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(7203, i)} de c&oacute;digo, {cif(9181, i)} de datos "
                          f"&middot; {cif(440, i)} rutinas &middot; comentado "
                          f"al <b>40,6 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; its title is the same picture as openMSX&rsquo;s VRAM, its four "
               "tunes give the same PSG registers as openMSX on every frame, and the voice&rsquo;s 4,806 samples are "
               "the ones that reach openMSX&rsquo;s PSG.",
            es="El cartucho ejecutado por nuestro propio emulador; su t&iacute;tulo es la misma imagen que la VRAM "
               "de openMSX, sus cuatro m&uacute;sicas dan los mismos registros del PSG que openMSX en todos los "
               "cuadros y las 4.806 muestras de la voz son las que llegan al PSG de openMSX.",
        ),
    ),
    dict(
        clave="barunba",
        grupo="namcot",
        titulo="Barunba",
        anio=1990,
        repo="https://github.com/antxiko/Barunba-disassembly",
        web="https://antxiko.github.io/Barunba-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX2 &middot; one 720 KB disk",
            es="Namcot &middot; MSX2 &middot; un disquete de 720 KB",
        ),
        claim=dict(
            en="A ship with a turret that turns, across five stages and their bosses, on a disk with no MSX-DOS "
               "that boots with its own loader and still carries <b>Namco&rsquo;s own source files</b>, EN.MAC "
               "and EM.EXT, with which the stage scripts are read. The maps of every stage and the ending "
               "<b>drawn by our own code</b> from the disk; stages, bosses and ending <b>played by the game</b> "
               "in our own emulator; the tunes from its own PSG engine, checked against the game; and what the "
               "disk hides: a tune and a file nobody plays, the directory of a development disk, test keys, and "
               "an ending that <b>breaks on an MSX2 with 64 KB of VRAM</b>.",
            es="Una nave con una torreta que gira, por cinco fases y sus jefes, en un disco sin MSX-DOS que "
               "arranca con su propio cargador y a&uacute;n lleva <b>los ficheros fuente de Namco</b>, EN.MAC y "
               "EM.EXT, con los que se leen los guiones de las fases. Los mapas de cada fase y el final "
               "<b>dibujados con c&oacute;digo nuestro</b> desde el disco; fases, jefes y final <b>jugados por "
               "el juego</b> en nuestro propio emulador; las m&uacute;sicas de su propio motor de PSG, cotejadas "
               "con el juego; y lo que esconde el disco: una m&uacute;sica y un fichero que nadie toca, el "
               "directorio de un disco de desarrollo, teclas de prueba y un final que <b>se rompe en un MSX2 "
               "con 64 KB de VRAM</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(1440, i)} sectors &middot; rebuilds the disk "
                          f"<b>byte for byte</b> &middot; 109 modules, {cif(18945, i)} of code &middot; "
                          f"{cif(1033, i)} routines &middot; commented to <b>42.7%</b>"),
            es=lambda i: (f"{cif(1440, i)} sectores &middot; rehace el disco "
                          f"<b>byte a byte</b> &middot; 109 m&oacute;dulos, {cif(18945, i)} de "
                          f"c&oacute;digo &middot; {cif(1033, i)} rutinas &middot; comentado al "
                          f"<b>42,7 %</b>"),
        ),
        nota=dict(
            en="Every picture drawn from the disk by our own code; the GIFs, games running in our own Z80 and "
               "V9938; the music from the disk&rsquo;s own sound engine.",
            es="Cada imagen dibujada desde el disco con c&oacute;digo nuestro; los GIF, partidas en nuestro "
               "propio Z80 y V9938; la m&uacute;sica, del motor de sonido del propio disco.",
        ),
    ),
    dict(
        clave="pacman",
        grupo="namcot",
        titulo="Pac-Man",
        anio=1984,
        repo="https://github.com/antxiko/PacMan-disassembly",
        web="https://antxiko.github.io/PacMan-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX &middot; 16 KB cartridge, two versions",
            es="Namcot &middot; MSX &middot; cartucho de 16 KB, dos versiones",
        ),
        claim=dict(
            en="Namco&rsquo;s 1980 arcade on the MSX, in <b>both versions</b> of the cartridge: the second is the "
               "first laid out again, with one bug fixed. The maze, the sprites and the fruit drawn from the ROM, games "
               "and the three cut-scenes played in GIF on our own emulator, the sounds from its own engine, and "
               "<b>how each ghost really chases</b>, compared with the arcade: a pink ghost that aims at the edge "
               "when Pac-Man looks left or up, frightened ghosts that flee instead of wandering, and in V1 "
               "<b>three ghosts frozen for a whole life</b>.",
            es="La recreativa de Namco de 1980 en MSX, en <b>las dos versiones</b> del cartucho: la segunda es la "
               "primera recolocada, con un fallo arreglado. El laberinto, los sprites y las frutas dibujados desde la "
               "ROM, partidas y los tres intermedios jugados en GIF en nuestro emulador, los sonidos de su propio "
               "motor y <b>c&oacute;mo persigue de verdad cada fantasma</b>, comparado con la recreativa: un "
               "fantasma rosa que apunta al borde cuando Pac-Man mira a la izquierda o arriba, fantasmas asustados "
               "que huyen en vez de vagar y, en la V1, <b>tres fantasmas quietos toda una vida</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; both versions reassemble <b>byte for byte</b> &middot; "
                          f"{cif(7298, i)} of code, {cif(9086, i)} of data "
                          f"&middot; {cif(437, i)} routines &middot; commented "
                          f"to <b>47.2%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; las dos versiones reensamblan <b>byte a byte</b> &middot; "
                          f"{cif(7298, i)} de c&oacute;digo, {cif(9086, i)} de datos "
                          f"&middot; {cif(437, i)} rutinas &middot; comentado "
                          f"al <b>47,2 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; in both versions its VRAM is byte for byte openMSX&rsquo;s "
               "and the start tune gives the same PSG registers in every frame.",
            es="El cartucho ejecutado por nuestro propio emulador; en las dos versiones su VRAM es byte a byte la "
               "de openMSX y la m&uacute;sica de salida da los mismos registros del PSG en cada cuadro.",
        ),
    ),
    dict(
        clave="digdug",
        grupo="namcot",
        titulo="Dig Dug",
        anio=1984,
        repo="https://github.com/antxiko/DigDug-disassembly",
        web="https://antxiko.github.io/DigDug-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX &middot; 16 KB cartridge",
            es="Namcot &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="Namco&rsquo;s 1982 arcade on the MSX: a pump, four layers of earth, falling rocks, Pookas and "
               "fire-breathing Fygars. The 16 rounds, the earth, the sprites and the vegetables drawn from the ROM and "
               "checked against the running cartridge, games, ghosts, fire and falling rocks played in GIF on our own "
               "emulator, the sounds from its own engine, and how the monsters chase you and when they turn into "
               "ghosts. Plus a bug measured frame by frame: <b>the fourth Fygar of each round never breathes fire</b>.",
            es="La recreativa de Namco de 1982 en MSX: una bomba de inflar, cuatro capas de tierra, rocas que caen, "
               "Pookas y Fygars que escupen fuego. Las 16 rondas, la tierra, los sprites y las verduras dibujados desde "
               "la ROM y cotejados con el cartucho ejecutado, partidas, fantasmas, fuego y rocas jugados en GIF en "
               "nuestro emulador, los sonidos de su propio motor, y c&oacute;mo persiguen los enemigos y cu&aacute;ndo "
               "se vuelven fantasmas. Y un fallo medido cuadro a cuadro: <b>el cuarto Fygar de cada ronda no echa "
               "fuego nunca</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(9348, i)} of code, {cif(7036, i)} of data "
                          f"&middot; {cif(514, i)} routines &middot; commented "
                          f"to <b>55.9%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(9348, i)} de c&oacute;digo, {cif(7036, i)} de datos "
                          f"&middot; {cif(514, i)} rutinas &middot; comentado "
                          f"al <b>55,9 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; its title screen is byte for byte openMSX&rsquo;s VRAM "
               "and the start tune gives the same PSG registers in every frame.",
            es="El cartucho ejecutado por nuestro propio emulador; su t&iacute;tulo es byte a byte la VRAM de "
               "openMSX y la m&uacute;sica de salida da los mismos registros del PSG en cada cuadro.",
        ),
    ),
    dict(
        clave="galaga",
        grupo="namcot",
        titulo="Galaga",
        anio=1984,
        repo="https://github.com/antxiko/Galaga-disassembly",
        web="https://antxiko.github.io/Galaga-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX &middot; 16 KB cartridge",
            es="Namcot &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="Namco&rsquo;s 1981 arcade on the MSX: forty enemies in formation, bosses with a tractor beam, the "
               "double ship and a challenging stage every fourth. Eleven tasks taking turns inside the interrupt, "
               "flight paths written as little programs, the graphics script, the title and the twenty sounds read "
               "from the ROM and checked against the running cartridge, and games, a challenge and the enemy that "
               "splits in three in GIF. Plus a bug measured by running it: <b>the GREAT at 7 million points is "
               "written into the colour table and never shows</b>.",
            es="La recreativa de Namco de 1981 en MSX: cuarenta enemigos en formaci&oacute;n, jefes con rayo "
               "tractor, la nave doble y una fase de desaf&iacute;o cada cuatro. Once tareas que se turnan dentro de "
               "la interrupci&oacute;n, rutas de vuelo escritas como peque&ntilde;os programas, el guion de los "
               "gr&aacute;ficos, el t&iacute;tulo y los veinte sonidos le&iacute;dos de la ROM y cotejados con el "
               "cartucho ejecutado, y partidas, un desaf&iacute;o y el enemigo que se parte en tres en GIF. Y un "
               "fallo medido ejecut&aacute;ndolo: <b>el GREAT de los 7 millones de puntos se escribe en la tabla "
               "de colores y no sale nunca</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(10239, i)} of code, {cif(6145, i)} of data "
                          f"&middot; {cif(666, i)} routines &middot; commented "
                          f"to <b>77.7%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(10239, i)} de c&oacute;digo, {cif(6145, i)} de datos "
                          f"&middot; {cif(666, i)} rutinas &middot; comentado "
                          f"al <b>77,7 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; the graphics and the title read from the ROM are byte for "
               "byte its VRAM, and the twenty sounds give the same PSG writes in every frame.",
            es="El cartucho ejecutado por nuestro propio emulador; los gr&aacute;ficos y el t&iacute;tulo le&iacute;dos "
               "de la ROM son byte a byte su VRAM, y los veinte sonidos dan las mismas escrituras al PSG en cada cuadro.",
        ),
    ),
    dict(
        clave="galaxian",
        grupo="namcot",
        titulo="Galaxian",
        anio=1984,
        repo="https://github.com/antxiko/Galaxian-disassembly",
        web="https://antxiko.github.io/Galaxian-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX &middot; 8 KB cartridge",
            es="Namcot &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="Namco&rsquo;s 1979 arcade on the MSX: up to forty-eight enemies in formation, divers that weave "
               "and a flagship that takes two escorts. The whole game a chain of states yielding every frame, a "
               "formation made of characters, six drawings rotated into twenty-four postures and a dive that is a "
               "spring; the title, the formation, the sprites and the tunes read from the ROM and checked against "
               "the running cartridge, and a game and a flagship sortie in GIF. Plus a bug measured by running "
               "it: <b>a million points shows as 000000</b>.",
            es="La recreativa de Namco de 1979 en MSX: hasta cuarenta y ocho enemigos en formaci&oacute;n, picados "
               "que culebrean y un jefe que se lleva a dos escoltas. Todo el juego una cadena de estados que ceden "
               "en cada cuadro, una formaci&oacute;n hecha de caracteres, seis dibujos girados que dan veinticuatro "
               "posturas y un picado que es un muelle; el t&iacute;tulo, la formaci&oacute;n, los sprites y las "
               "melod&iacute;as le&iacute;dos de la ROM y cotejados con el cartucho ejecutado, y una partida y una "
               "salida del jefe en GIF. Y un fallo medido ejecut&aacute;ndolo: <b>un mill&oacute;n de puntos sale "
               "como 000000</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5393, i)} of code, {cif(2799, i)} of data "
                          f"&middot; {cif(259, i)} routines &middot; commented "
                          f"to <b>66.4%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5393, i)} de c&oacute;digo, {cif(2799, i)} de datos "
                          f"&middot; {cif(259, i)} rutinas &middot; comentado "
                          f"al <b>66,4 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; the graphics, the title and the formation read from the ROM "
               "are byte for byte its VRAM, and the eight sounds come from running its own sound routine.",
            es="El cartucho ejecutado por nuestro propio emulador; los gr&aacute;ficos, el t&iacute;tulo y la "
               "formaci&oacute;n le&iacute;dos de la ROM son byte a byte su VRAM, y los ocho sonidos salen de "
               "ejecutar su propia rutina de sonido.",
        ),
    ),
    dict(
        clave="warpwarp",
        grupo="namcot",
        titulo="Warp &amp; Warp",
        anio=1984,
        repo="https://github.com/antxiko/WarpWarp-disassembly",
        web="https://antxiko.github.io/WarpWarp-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX &middot; 8 KB cartridge",
            es="Namcot &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="Namco&rsquo;s 1981 arcade on the MSX: two worlds joined by a gate, one where you shoot and one where you "
               "drop bombs. Seven coroutines with a stack each, a screen that sits at the same address in RAM and in "
               "VRAM, the rule that brings out the runaway and what each enemy is worth depending on where it falls; two "
               "whole rounds played in GIF by a script that follows the listing&rsquo;s rules, and every text "
               "translated. Plus <b>enemies that ease off after 20 seconds because the program misreads its own table, "
               "and a gate where nobody dies</b>.",
            es="La recreativa de Namco de 1981 en MSX: dos mundos unidos por una puerta, uno donde se dispara y otro donde "
               "se dejan bombas. Siete corrutinas con su propia pila, una pantalla que ocupa la misma direcci&oacute;n "
               "en la RAM y en la VRAM, la regla que hace salir al fugitivo y lo que vale cada enemigo seg&uacute;n "
               "d&oacute;nde caiga; dos rondas enteras en GIF jugadas por un guion que sigue las reglas del listado y "
               "todos los textos traducidos. Y <b>unos enemigos que aflojan a los 20 segundos porque el programa lee mal "
               "su propia tabla, y una puerta en la que no se muere</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5260, i)} of code, {cif(2932, i)} of data "
                          f"&middot; {cif(348, i)} routines &middot; commented "
                          f"to <b>48.9%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5260, i)} de c&oacute;digo, {cif(2932, i)} de datos "
                          f"&middot; {cif(348, i)} rutinas &middot; comentado "
                          f"al <b>48,9 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; the title, both worlds, the blasts and the fourteen tunes read from "
               "the ROM match what it draws and plays.",
            es="El cartucho ejecutado por nuestro propio emulador; el t&iacute;tulo, los dos mundos, las explosiones y las "
               "catorce melod&iacute;as le&iacute;dos de la ROM coinciden con lo que pinta y toca.",
        ),
    ),
    dict(
        clave="minigolf",
        grupo="namcot",
        titulo="Mini Golf",
        anio=1985,
        repo="https://github.com/antxiko/MiniGolf-disassembly",
        web="https://antxiko.github.io/MiniGolf-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX &middot; 16 KB cartridge",
            es="Namcot &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="Eighteen holes, thirteen clubs, wind, bunkers and lakes in 16 KB. The game draws each hole with curves and "
               "then looks at the colour of the screen to know where the ball landed; the 18 holes and the 18 greens read "
               "from the ROM match the running cartridge byte for byte, and a script that works out every shot from the "
               "listing&rsquo;s rules plays whole holes in GIF, hole in one included. Plus <b>a ball that sometimes skips "
               "on water, a SELECT nobody mentions and a winner message nobody has time to read</b>.",
            es="Dieciocho hoyos, trece palos, viento, b&uacute;nkers y lagos en 16 KB. El juego dibuja cada hoyo con curvas "
               "y luego mira el color de la pantalla para saber d&oacute;nde ha ca&iacute;do la bola; los 18 hoyos y los "
               "18 greens le&iacute;dos de la ROM coinciden byte a byte con el cartucho en marcha, y un guion que calcula "
               "cada golpe con las reglas del listado juega hoyos enteros en GIF, con hoyo en uno incluido. Y <b>una bola "
               "que a veces bota en el agua, un SELECT que nadie cuenta y un mensaje de ganador que no da tiempo a "
               "leer</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(11206, i)} of code, {cif(5178, i)} of data "
                          f"&middot; {cif(620, i)} routines &middot; commented "
                          f"to <b>47.9%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(11206, i)} de c&oacute;digo, {cif(5178, i)} de datos "
                          f"&middot; {cif(620, i)} rutinas &middot; comentado "
                          f"al <b>47,9 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; the title, the 18 holes, the 18 greens and the scorecard read from "
               "the ROM match its VRAM, and the flight worked out in Python matches the ball dot by dot.",
            es="El cartucho ejecutado por nuestro propio emulador; el t&iacute;tulo, los 18 hoyos, los 18 greens y la "
               "tarjeta le&iacute;dos de la ROM coinciden con su VRAM, y el vuelo calculado en Python coincide con la bola "
               "punto por punto.",
        ),
    ),
    dict(
        clave="f1douchuuki",
        grupo="namcot",
        titulo="F1 Douchuuki",
        anio=1990,
        repo="https://github.com/antxiko/F1Douchuuki-disassembly",
        web="https://antxiko.github.io/F1Douchuuki-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX2 &middot; 720 KB floppy disk",
            es="Namcot &middot; MSX2 &middot; disquete de 720 KB",
        ),
        claim=dict(
            en="The 1990 Formula 1 season on the motorways of Japan, with lorries in the way. All 16 circuits in full, every text "
               "translated, and <b>the screens of a shogi game left on the disk and a sentence the game says twice</b>.",
            es="El Mundial de F&oacute;rmula 1 de 1990 por las autopistas de Jap&oacute;n, con camiones de por medio. Los 16 circuitos "
               "enteros, cada texto traducido, y <b>las pantallas de un shogi que se quedaron en el disquete y una frase que el juego "
               "dice dos veces</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(737280, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(34148, i)} of code and {cif(359580, i)} of data "
                          f"&middot; {cif(2177, i)} routines &middot; commented "
                          f"to <b>47.9%</b>"),
            es=lambda i: (f"{cif(737280, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(34148, i)} de c&oacute;digo y {cif(359580, i)} de datos "
                          f"&middot; {cif(2177, i)} rutinas &middot; comentado "
                          f"al <b>47,9 %</b>"),
        ),
        nota=dict(
            en="The circuits are drawn by the game's own routine, from end to end. The tunes come from running its own sound engine.",
            es="Los circuitos los pinta la rutina del propio juego, de punta a punta. Las m&uacute;sicas salen de ejecutar su propio motor.",
        ),
    ),
    dict(
        clave="diskng2",
        grupo="namcot",
        titulo="Disk NG 2",
        anio=1990,
        repo="https://github.com/antxiko/DiskNG2-disassembly",
        web="https://antxiko.github.io/DiskNG2-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX2 &middot; 720 KB floppy disk",
            es="Namcot &middot; MSX2 &middot; disquete de 720 KB",
        ),
        claim=dict(
            en="Five Namco classics and SHM on one disk, with their menu. The Japanese title screen translated, and <b>a secret key that "
               "changes the music, a Mappy that never goes quiet and a piece of a PC-98</b>.",
            es="Cinco cl&aacute;sicos de Namco y SHM en un disquete, con su men&uacute;. La portada en japon&eacute;s, traducida, y <b>una "
               "tecla secreta que cambia la m&uacute;sica, un Mappy que no se calla nunca y un trozo de un PC-98</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(737280, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(4300, i)} of code and {cif(40244, i)} of data, besides the six games already taken apart "
                          f"&middot; {cif(235, i)} routines &middot; commented "
                          f"to <b>71.8%</b>"),
            es=lambda i: (f"{cif(737280, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(4300, i)} de c&oacute;digo y {cif(40244, i)} de datos, aparte de los seis juegos ya desmontados "
                          f"&middot; {cif(235, i)} rutinas &middot; comentado "
                          f"al <b>71,8 %</b>"),
        ),
        nota=dict(
            en="The disk run by our own emulator, with each altered game measured against its cartridge. The tunes come from running its "
               "own sound engine.",
            es="El disquete ejecutado por nuestro propio emulador, y cada juego retocado, medido frente a su cartucho. Las "
               "m&uacute;sicas salen de ejecutar su propio motor.",
        ),
    ),
    dict(
        clave="shm",
        grupo="namcot",
        titulo="SHM",
        anio=1989,
        repo="https://github.com/antxiko/SHM-disassembly",
        web="https://antxiko.github.io/SHM-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX &middot; 34 KB, from Disk NG 2",
            es="Namcot &middot; MSX &middot; 34 KB, del Disk NG 2",
        ),
        claim=dict(
            en="An into-the-screen shooter: its six stages in full, the 17 enemies on the move, and how to beat the three bosses. Plus "
               "<b>a switch for not dying, free hits on the bosses, and an enemy that never comes out</b>.",
            es="Un juego de naves hacia el fondo de la pantalla: sus seis fases enteras, los 17 enemigos en movimiento y c&oacute;mo se "
               "vence a los tres jefes. Y <b>un interruptor para no morir, golpes de regalo contra los jefes y un enemigo que nunca "
               "sale</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(34816, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(15402, i)} of code and {cif(19414, i)} of data "
                          f"&middot; {cif(1157, i)} routines &middot; commented "
                          f"to <b>47.2%</b>"),
            es=lambda i: (f"{cif(34816, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(15402, i)} de c&oacute;digo y {cif(19414, i)} de datos "
                          f"&middot; {cif(1157, i)} rutinas &middot; comentado "
                          f"al <b>47,2 %</b>"),
        ),
        nota=dict(
            en="Every enemy routine was run on our own emulator to check which way it goes; the videos are played by a pilot that "
               "follows the rules read in the listing, and the sounds come from running its own sound engine.",
            es="Las rutinas de los enemigos est&aacute;n ejecutadas en nuestro propio emulador para comprobar hacia d&oacute;nde van; en "
               "los v&iacute;deos juega un piloto con las reglas le&iacute;das en el listado, y los sonidos salen de ejecutar su propio "
               "motor.",
        ),
    ),
    dict(
        clave="diskng1",
        grupo="namcot",
        titulo="Disk NG 1",
        anio=1989,
        repo="https://github.com/antxiko/DiskNG1-disassembly",
        web="https://antxiko.github.io/DiskNG1-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX2 &middot; 720 KB floppy disk",
            es="Namcot &middot; MSX2 &middot; disquete de 720 KB",
        ),
        claim=dict(
            en="Six Namco games on one disk, with a menu and a tune for each. The Japanese title screen translated, and <b>a copy "
               "protection with a hole in it, and a King &amp; Balloon that was assembled again with a hidden signature</b>.",
            es="Seis juegos de Namco en un disquete, con un men&uacute; y una m&uacute;sica para cada uno. La portada en japon&eacute;s, "
               "traducida, y <b>una protecci&oacute;n anticopia con un agujero, y un King &amp; Balloon vuelto a ensamblar con una firma "
               "escondida</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(737280, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(14201, i)} of code and {cif(45703, i)} of data, besides the five games already taken apart "
                          f"&middot; {cif(831, i)} routines &middot; commented "
                          f"to <b>66.4%</b>"),
            es=lambda i: (f"{cif(737280, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(14201, i)} de c&oacute;digo y {cif(45703, i)} de datos, aparte de los cinco juegos ya desmontados "
                          f"&middot; {cif(831, i)} rutinas &middot; comentado "
                          f"al <b>66,4 %</b>"),
        ),
        nota=dict(
            en="The disk run by our own emulator, bad sector included: every case of the protection was tried. The tunes come from "
               "running its own sound engine.",
            es="El disquete ejecutado por nuestro propio emulador, con su sector malo: todos los casos de la protecci&oacute;n "
               "est&aacute;n probados. Las m&uacute;sicas salen de ejecutar su propio motor.",
        ),
    ),
    dict(
        clave="xvm",
        grupo="namcot",
        titulo="XVM",
        anio=1989,
        repo="https://github.com/antxiko/XVM-disassembly",
        web="https://antxiko.github.io/XVM-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX &middot; 32 KB, from Disk NG 1",
            es="Namcot &middot; MSX &middot; 32 KB, del Disk NG 1",
        ),
        claim=dict(
            en="A shooter with shots for the sky and bombs for the ground: its three stages in full, every enemy moving and when each "
               "item comes out. Plus <b>a demo that is your own last game, and an enemy that never manages to shoot</b>.",
            es="Un juego de naves con disparos para el cielo y bombas para el suelo: sus tres fases enteras, todos los enemigos en "
               "movimiento y cu&aacute;ndo sale cada premio. Y <b>una demo que es tu propia &uacute;ltima partida, y un enemigo que "
               "nunca llega a disparar</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(10537, i)} of code and {cif(22231, i)} of data "
                          f"&middot; {cif(757, i)} routines &middot; commented "
                          f"to <b>45.5%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(10537, i)} de c&oacute;digo y {cif(22231, i)} de datos "
                          f"&middot; {cif(757, i)} rutinas &middot; comentado "
                          f"al <b>45,5 %</b>"),
        ),
        nota=dict(
            en="The three stages drawn from the ROM match, tile by tile and to the end, what the program draws when run by our own "
               "emulator; the sounds come from running its own sound engine.",
            es="Las tres fases dibujadas desde la ROM coinciden, casilla a casilla y hasta el final, con lo que pinta el programa en "
               "nuestro propio emulador; los sonidos salen de ejecutar su propio motor.",
        ),
    ),
    dict(
        clave="homeruncontest",
        grupo="namcot",
        titulo="Family Stadium - Homerun Contest",
        anio=1989,
        repo="https://github.com/antxiko/HomerunContest-disassembly",
        web="https://antxiko.github.io/HomerunContest-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX2 &middot; 720 KB floppy disk",
            es="Namcot &middot; MSX2 &middot; disquete de 720 KB",
        ),
        claim=dict(
            en="One pitcher against one batter: how every hit is worked out, the 60 players with their Japanese names, both ballparks "
               "in full and five tunes. Plus <b>a woman pitcher who was drawn and never shown, and the bug that calls you a loser when "
               "you beat everyone</b>.",
            es="Un lanzador contra un bateador: c&oacute;mo se calcula cada golpe, los 60 jugadores con sus nombres en japon&eacute;s, "
               "los dos estadios enteros y cinco m&uacute;sicas. Y <b>una lanzadora dibujada que el juego nunca ense&ntilde;a, y el "
               "fallo que te da por perdedor cuando ganas a todos</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(737280, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(19900, i)} of code, {cif(250436, i)} of data, the rest empty sectors "
                          f"&middot; {cif(1205, i)} routines &middot; commented "
                          f"to <b>53.0%</b>"),
            es=lambda i: (f"{cif(737280, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(19900, i)} de c&oacute;digo, {cif(250436, i)} de datos y el resto, sectores vac&iacute;os "
                          f"&middot; {cif(1205, i)} rutinas &middot; comentado "
                          f"al <b>53,0 %</b>"),
        ),
        nota=dict(
            en="The disk run by our own emulator; tiles, fields and palettes put together from its data are identical to what the game "
               "leaves in VRAM, and the sounds come from running its own sound engine.",
            es="El disquete ejecutado por nuestro propio emulador; las casillas, los campos y las paletas montados desde sus datos son "
               "id&eacute;nticos a lo que el juego deja en la VRAM, y los sonidos salen de ejecutar su propio motor.",
        ),
    ),
    dict(
        clave="familystadium",
        grupo="namcot",
        titulo="Family Stadium Pro Baseball",
        anio=1989,
        repo="https://github.com/antxiko/FamilyStadium-disassembly",
        web="https://antxiko.github.io/FamilyStadium-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX2 &middot; 256 KB MegaROM",
            es="Namcot &middot; MSX2 &middot; MegaROM de 256 KB",
        ),
        claim=dict(
            en="Baseball by the numbers: how a pitch and a hit are worked out, the 21 rosters player by player, both ballparks in "
               "full, the pennant race and its password, 13 tunes and 17 voices. Plus <b>three hidden teams, one of them made of MSX "
               "magazines, and a metro line posing as a team</b>.",
            es="El b&eacute;isbol con todas sus cuentas: c&oacute;mo se calcula un lanzamiento y un golpe, las 21 plantillas jugador "
               "a jugador, los dos estadios enteros, la liga y su clave, 13 m&uacute;sicas y 17 voces. Y <b>tres equipos escondidos, "
               "uno de revistas del MSX, y una l&iacute;nea de metro que hace de equipo</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(35469, i)} of code, {cif(226675, i)} of data "
                          f"&middot; {cif(1899, i)} routines &middot; commented "
                          f"to <b>54.0%</b>"),
            es=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(35469, i)} de c&oacute;digo, {cif(226675, i)} de datos "
                          f"&middot; {cif(1899, i)} rutinas &middot; comentado "
                          f"al <b>54,0 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; tiles, fields, poses and palettes put together from the ROM are identical to "
               "what it leaves in VRAM, and the sounds come from running its own sound engine.",
            es="El cartucho ejecutado por nuestro propio emulador; las casillas, los campos, las posturas y las paletas montadas desde "
               "la ROM son id&eacute;nticas a lo que deja en la VRAM, y los sonidos salen de ejecutar su propio motor.",
        ),
    ),
    dict(
        clave="pacmania",
        grupo="namcot",
        titulo="Pac-Mania",
        anio=1989,
        repo="https://github.com/antxiko/PacMania-disassembly",
        web="https://antxiko.github.io/PacMania-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX2 &middot; 256 KB MegaROM",
            es="Namcot &middot; MSX2 &middot; MegaROM de 256 KB",
        ),
        claim=dict(
            en="Pac-Man in perspective, and jumping. The four whole worlds in all their colours, how each of the nine ghosts hunts, "
               "the 23 rounds, the theatre shows and eleven songs on two chips. And <b>a cartridge with a make-believe MSX-DOS "
               "inside, a game written in C and a hidden speed menu</b>.",
            es="Pac-Man en perspectiva, y saltando. Los cuatro mundos enteros con todos sus colores, c&oacute;mo persigue cada uno "
               "de los nueve fantasmas, las 23 rondas, los cuentos del teatro y once canciones por dos chips. Y <b>un cartucho con "
               "un MSX-DOS de mentira dentro, un juego escrito en C y un men&uacute; de velocidad escondido</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(34306, i)} of code, {cif(227838, i)} of data "
                          f"&middot; {cif(982, i)} routines &middot; commented "
                          f"to <b>58.7%</b>"),
            es=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(34306, i)} de c&oacute;digo, {cif(227838, i)} de datos "
                          f"&middot; {cif(982, i)} rutinas &middot; comentado "
                          f"al <b>58,7 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; the twelve mazes put together from the ROM are identical, line by line, to the "
               "ones it leaves in video memory, and the sounds come from running its own player.",
            es="El cartucho ejecutado por nuestro propio emulador; los doce laberintos montados desde la ROM son id&eacute;nticos, "
               "l&iacute;nea a l&iacute;nea, a los que deja en la memoria de v&iacute;deo, y los sonidos salen de ejecutar su propio "
               "reproductor.",
        ),
    ),
    dict(
        clave="xevious",
        grupo="namcot",
        titulo="Xevious - Fardraut Saga",
        anio=1988,
        repo="https://github.com/antxiko/Xevious-disassembly",
        web="https://antxiko.github.io/Xevious-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX2 &middot; 256 KB MegaROM",
            es="Namcot &middot; MSX2 &middot; MegaROM de 256 KB",
        ),
        claim=dict(
            en="Two games in one: the arcade Xevious and a new one with four ships, a battleship and an ending. The whole map and the "
               "32 areas cut out of it, every enemy, the 128 waves and 44 sounds on three chips. Plus <b>a secret screen, a mock "
               "ship table and a head of Pac-Man that never shows up</b>.",
            es="Dos juegos en uno: el Xevious del recreativo y otro nuevo con cuatro naves, un acorazado y final. El mapa entero y "
               "las 32 zonas que se recortan de &eacute;l, todos los enemigos, las 128 oleadas y 44 sonidos con tres chips. Y "
               "<b>una pantalla secreta, una tabla de naves de mentira y una cabeza de Pac-Man que no sale nunca</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(22151, i)} of code, {cif(239993, i)} of data "
                          f"&middot; {cif(1056, i)} routines &middot; commented "
                          f"to <b>60.1%</b>"),
            es=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(22151, i)} de c&oacute;digo, {cif(239993, i)} de datos "
                          f"&middot; {cif(1056, i)} rutinas &middot; comentado "
                          f"al <b>60,1 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; the 32 areas put together from the ROM are identical, row by row, to the ones "
               "it reads, and the sounds come from running its own sound engine.",
            es="El cartucho ejecutado por nuestro propio emulador; las 32 zonas montadas desde la ROM son id&eacute;nticas, fila a "
               "fila, a las que lee, y los sonidos salen de ejecutar su propio motor de sonido.",
        ),
    ),
    dict(
        clave="returnofishtar",
        grupo="namcot",
        titulo="The Return of Ishtar",
        anio=1988,
        repo="https://github.com/antxiko/ReturnOfIshtar-disassembly",
        web="https://antxiko.github.io/ReturnOfIshtar-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX2 &middot; 256 KB MegaROM",
            es="Namcot &middot; MSX2 &middot; MegaROM de 256 KB",
        ),
        claim=dict(
            en="The 128 floors of the tower with their enemies and where every door leads, what each of the 64 spells really "
               "does, the 65 enemies, twelve tunes, 23 effects and the whole ending. Plus <b>ten hidden chests, 122 fake keys, "
               "a man asleep at his computer, three spells that do nothing and a password worth 65,535 MP</b>.",
            es="Los 128 pisos de la torre con sus enemigos y a d&oacute;nde lleva cada puerta, lo que hace de verdad cada uno de "
               "los 64 hechizos, los 65 enemigos, doce m&uacute;sicas, 23 efectos y el final entero. Y <b>diez cofres "
               "escondidos, 122 llaves falsas, un hombre dormido ante su ordenador, tres hechizos que no hacen nada y una "
               "palabra de paso que da 65.535 de MP</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(39876, i)} of code, {cif(222268, i)} of data "
                          f"&middot; {cif(2336, i)} routines &middot; commented "
                          f"to <b>52.3%</b>"),
            es=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(39876, i)} de c&oacute;digo, {cif(222268, i)} de datos "
                          f"&middot; {cif(2336, i)} rutinas &middot; comentado "
                          f"al <b>52,3 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; the 128 maps put together from the ROM are identical, cell by cell, to "
               "the ones it builds, and the sounds come from running its own sound engine.",
            es="El cartucho ejecutado por nuestro propio emulador; los 128 planos montados desde la ROM son id&eacute;nticos, "
               "casilla a casilla, a los que monta, y los sonidos salen de ejecutar su propio motor de sonido.",
        ),
    ),
    dict(
        clave="dragonbuster",
        grupo="namcot",
        titulo="Dragon Buster",
        anio=1987,
        repo="https://github.com/antxiko/DragonBuster-disassembly",
        web="https://antxiko.github.io/DragonBuster-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX2 &middot; 128 KB MegaROM",
            es="Namcot &middot; MSX2 &middot; MegaROM de 128 KB",
        ),
        claim=dict(
            en="Ten map screens, 62 castles and eight dragons. Where the way out of every castle is and what every guardian "
               "holds, the 19 complete plans put together from the ROM, nine enemies, four guardians and the weak spot of "
               "each dragon, a whole dragon fight played by a script that follows the listing, twelve tunes and 23 effects. "
               "Plus <b>four keys that make you invulnerable for ever, an enemy drawn in full that never appears and a tune "
               "the game never plays</b>.",
            es="Diez pantallas de mapa, 62 castillos y ocho dragones. D&oacute;nde est&aacute; la salida de cada castillo y "
               "qu&eacute; guarda cada guardi&aacute;n, los 19 planos completos montados desde la ROM, nueve enemigos, cuatro "
               "guardianes y el punto d&eacute;bil de cada drag&oacute;n, una pelea entera jugada por un guion que sigue el "
               "listado, doce canciones y 23 efectos. Y <b>cuatro teclas que hacen invulnerable para siempre, un enemigo "
               "dibujado entero que no sale nunca y una canci&oacute;n que el juego no toca</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(37369, i)} of code, {cif(93703, i)} of data "
                          f"&middot; {cif(1456, i)} routines &middot; commented "
                          f"to <b>58.9%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(37369, i)} de c&oacute;digo, {cif(93703, i)} de datos "
                          f"&middot; {cif(1456, i)} rutinas &middot; comentado "
                          f"al <b>58,9 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; the title screen, the map, the castle rooms and the dragon, put together "
               "from the ROM, match what it paints, and the sounds come from running its own sound engine.",
            es="El cartucho ejecutado por nuestro propio emulador; la portada, el mapa, las salas y el drag&oacute;n, montados "
               "desde la ROM, coinciden con lo que pinta, y los sonidos salen de ejecutar su propio motor de sonido.",
        ),
    ),
    dict(
        clave="towerofdruaga",
        grupo="namcot",
        titulo="The Tower of Druaga",
        anio=1986,
        repo="https://github.com/antxiko/TowerOfDruaga-disassembly",
        web="https://antxiko.github.io/TowerOfDruaga-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX &middot; 32 KB cartridge",
            es="Namcot &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en="Namco&rsquo;s 1984 arcade on the MSX: 60 floors, and on each one a chest that only appears if you do "
               "something the game never explains. What to do on every floor and what every treasure does, read from the "
               "code; the 60 mazes and all the characters drawn from the ROM, a whole floor and the ending played in GIF "
               "by a script that follows the listing&rsquo;s rules, seven tunes and eleven effects. Plus <b>a trick that "
               "keeps anyone from killing Gilgamesh, back stabs that work the wrong way round, and six treasures that do "
               "nothing at all</b>.",
            es="La recreativa de Namco de 1984 en MSX: 60 plantas, y en cada una un cofre que solo sale si se hace algo que "
               "el juego nunca explica. Qu&eacute; hay que hacer en cada planta y qu&eacute; hace cada tesoro, "
               "le&iacute;do del c&oacute;digo; los 60 laberintos y todos los personajes dibujados desde la ROM, una "
               "planta entera y el final en GIF jugados por un guion que sigue las reglas del listado, siete "
               "m&uacute;sicas y once efectos. Y <b>un truco para que nadie mate a Gilgamesh, golpes por la espalda que "
               "van al rev&eacute;s y seis tesoros que no hacen nada</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(14642, i)} of code, {cif(18126, i)} of data "
                          f"&middot; {cif(985, i)} routines &middot; commented "
                          f"to <b>45.2%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(14642, i)} de c&oacute;digo, {cif(18126, i)} de datos "
                          f"&middot; {cif(985, i)} rutinas &middot; comentado "
                          f"al <b>45,2 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; the 60 mazes, the graphics and who appears on each floor, read from "
               "the ROM, match what it does, and the sounds come from running its own sound engine.",
            es="El cartucho ejecutado por nuestro propio emulador; los 60 laberintos, los gr&aacute;ficos y qui&eacute;n "
               "sale en cada planta, le&iacute;dos de la ROM, coinciden con lo que hace, y los sonidos salen de ejecutar "
               "su propio motor de sonido.",
        ),
    ),
    dict(
        clave="tankbattalion",
        grupo="namcot",
        titulo="Tank Battalion",
        anio=1984,
        repo="https://github.com/antxiko/TankBattalion-disassembly",
        web="https://antxiko.github.io/TankBattalion-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX &middot; 8 KB cartridge",
            es="Namcot &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="Namco&rsquo;s 1980 arcade on the MSX: one tank, an eagle to defend and twenty enemy tanks per round among "
               "brick walls that crumble piece by piece. Three coroutines with a stack each, a map that sits at the same "
               "address in RAM and in VRAM, tanks drawn facing one way and rotated at the start; the 16 rounds, the "
               "difficulty tables and the points read from the ROM and checked against the running cartridge, a whole "
               "round played in GIF by a script that follows the listing&rsquo;s rules, every text translated. Plus <b>a "
               "complete map that no round uses, and a cartridge that misspells its own name</b>.",
            es="La recreativa de Namco de 1980 en MSX: un tanque, un &aacute;guila que defender y veinte tanques enemigos "
               "por ronda entre paredes de ladrillo que se rompen a trozos. Tres corrutinas con su propia pila, un mapa "
               "que ocupa la misma direcci&oacute;n en la RAM y en la VRAM, tanques dibujados en un solo rumbo y girados "
               "al empezar; las 16 rondas, las tablas de dificultad y los puntos le&iacute;dos de la ROM y cotejados con "
               "el cartucho ejecutado, una ronda entera en GIF jugada por un guion que sigue las reglas del listado y "
               "todos los textos traducidos. Y <b>un mapa completo que ninguna ronda usa, y un cartucho que escribe mal "
               "su propio nombre</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5452, i)} of code, {cif(2740, i)} of data "
                          f"&middot; {cif(341, i)} routines &middot; commented "
                          f"to <b>50.2%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5452, i)} de c&oacute;digo, {cif(2740, i)} de datos "
                          f"&middot; {cif(341, i)} rutinas &middot; comentado "
                          f"al <b>50,2 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; the title and the maps of the 16 rounds read from the ROM match "
               "its VRAM, and the seven sounds come from running its own sound engine.",
            es="El cartucho ejecutado por nuestro propio emulador; el t&iacute;tulo y los mapas de las 16 rondas "
               "le&iacute;dos de la ROM coinciden con su VRAM, y los siete sonidos salen de ejecutar su propio motor de "
               "sonido.",
        ),
    ),
    dict(
        clave="rallyx",
        grupo="namcot",
        titulo="Rally-X",
        anio=1984,
        repo="https://github.com/antxiko/RallyX-disassembly",
        web="https://antxiko.github.io/RallyX-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX &middot; 16 KB cartridge",
            es="Namcot &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="Namco&rsquo;s 1980 arcade on the MSX: a blue car, ten flags hidden in a maze seven times as tall as "
               "the screen, red cars chasing it and a smoke screen to shake them off. A script that yields the frame "
               "to the interrupt, two VRAM pages taking turns, four mazes stored at one bit per tile and drawn with 16 "
               "shapes, a road that scrolls pixel by pixel by rewriting 16 patterns; the mazes, the sprites and the "
               "texts read from the ROM and checked against the running cartridge, a game played in GIF by a script "
               "that follows the listing&rsquo;s rules, every text translated. Plus <b>a zero written one byte off in "
               "the sound engine, and a title that loads its own code as graphics</b>.",
            es="La recreativa de Namco de 1980 en MSX: un coche azul, diez banderas escondidas en un laberinto siete "
               "veces m&aacute;s alto que la pantalla, coches rojos que lo persiguen y una nube de humo para "
               "quit&aacute;rselos de encima. Un guion que cede el cuadro a la interrupci&oacute;n, dos p&aacute;ginas "
               "de VRAM que se turnan, cuatro laberintos guardados a un bit por casilla y dibujados con 16 formas, una "
               "carretera que se desliza p&iacute;xel a p&iacute;xel reescribiendo 16 patrones; los laberintos, los "
               "sprites y los textos le&iacute;dos de la ROM y cotejados con el cartucho ejecutado, una partida en GIF "
               "jugada por un guion que sigue las reglas del listado y todos los textos traducidos. Y <b>un cero "
               "escrito un byte m&aacute;s all&aacute; en el motor de sonido, y un t&iacute;tulo que carga su propio "
               "c&oacute;digo como gr&aacute;ficos</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(7362, i)} of code, {cif(9022, i)} of data "
                          f"&middot; {cif(362, i)} routines &middot; commented "
                          f"to <b>46.3%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(7362, i)} de c&oacute;digo, {cif(9022, i)} de datos "
                          f"&middot; {cif(362, i)} rutinas &middot; comentado "
                          f"al <b>46,3 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; the screens and the four maze maps read from the ROM are byte "
               "for byte its VRAM and RAM, and the twelve pieces of music and sound come from running its own sound "
               "engine.",
            es="El cartucho ejecutado por nuestro propio emulador; las pantallas y los mapas de los cuatro laberintos "
               "le&iacute;dos de la ROM son byte a byte su VRAM y su RAM, y las doce piezas de m&uacute;sica y sonido "
               "salen de ejecutar su propio motor de sonido.",
        ),
    ),
    dict(
        clave="mappy",
        grupo="namcot",
        titulo="Mappy",
        anio=1984,
        repo="https://github.com/antxiko/Mappy-disassembly",
        web="https://antxiko.github.io/Mappy-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX &middot; 16 KB cartridge",
            es="Namcot &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="Namco&rsquo;s 1983 arcade on the MSX: a police mouse, a five-storey mansion with trampolines and a "
               "gang of cats that has stolen eight items. Five tasks with their own stacks handing the frame to one "
               "another, a mansion twice the width of the screen stored at half a byte per tile, doors that push and "
               "microwave waves; the eight rounds, the sprites and the texts read from the ROM and checked against "
               "the running cartridge, a game played in GIF by a pilot that follows the listing&rsquo;s rules, every "
               "text translated. Plus what nobody calls: <b>a memory viewer behind F1-F5 and CODE, and a lying cat "
               "that is never loaded</b>.",
            es="La recreativa de Namco de 1983 en MSX: un rat&oacute;n polic&iacute;a, una mansi&oacute;n de cinco "
               "pisos con camas el&aacute;sticas y una banda de gatos que ha robado ocho objetos. Cinco tareas con su "
               "propia pila que se pasan el cuadro, una mansi&oacute;n el doble de ancha que la pantalla guardada a "
               "medio byte por casilla, puertas que empujan y ondas de microondas; las ocho rondas, los sprites y los "
               "textos le&iacute;dos de la ROM y cotejados con el cartucho ejecutado, una partida en GIF jugada por "
               "un piloto que sigue las reglas del listado y todos los textos traducidos. Y lo que nadie llama: "
               "<b>un visor de memoria tras F1-F5 y CODE, y un gato tumbado que nunca se carga</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(10078, i)} of code, {cif(6306, i)} of data "
                          f"&middot; {cif(616, i)} routines &middot; commented "
                          f"to <b>46.7%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(10078, i)} de c&oacute;digo, {cif(6306, i)} de datos "
                          f"&middot; {cif(616, i)} rutinas &middot; comentado "
                          f"al <b>46,7 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; the eight round maps read from the ROM are byte for byte its "
               "RAM, and the nine pieces of music and sound come from running its own sound engine.",
            es="El cartucho ejecutado por nuestro propio emulador; los mapas de las ocho rondas le&iacute;dos de la "
               "ROM son byte a byte su RAM, y las nueve piezas de m&uacute;sica y sonido salen de ejecutar su propio "
               "motor de sonido.",
        ),
    ),
    dict(
        clave="kingballoon",
        grupo="namcot",
        titulo="King &amp; Balloon",
        anio=1984,
        repo="https://github.com/antxiko/KingBalloon-disassembly",
        web="https://antxiko.github.io/KingBalloon-disassembly/",
        meta=dict(
            en="Namcot &middot; MSX &middot; 16 KB cartridge",
            es="Namcot &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="Namco&rsquo;s 1980 arcade on the MSX: thirty-two swaying balloons, a cannon and a king who gets "
               "carried off. Eighteen tasks with their own stacks handing the frame to one another, a sway that is "
               "a change of character set, a trio that merges into a big balloon and a graphics decompressor with "
               "eleven commands; the graphics, the title, the sprites and the texts read from the ROM and checked "
               "against the running cartridge, the king rescued and the big balloon in GIF, every text translated. "
               "Plus what nobody calls: <b>a test mode with infinite lives and a command that would build the logo "
               "from nine letters</b>.",
            es="La recreativa de Namco de 1980 en MSX: treinta y dos globos que se balancean, un ca&ntilde;&oacute;n "
               "y un rey al que se llevan volando. Dieciocho tareas con su propia pila que se pasan el cuadro, un "
               "balanceo que es cambiar de juego de caracteres, un tr&iacute;o que se junta en un globo grande y un "
               "descompresor de gr&aacute;ficos de once &oacute;rdenes; los gr&aacute;ficos, el t&iacute;tulo, los "
               "sprites y los textos le&iacute;dos de la ROM y cotejados con el cartucho ejecutado, el rey salvado y "
               "el globo grande en GIF, y todos los textos traducidos. Y lo que nadie llama: <b>un modo de pruebas "
               "con vidas sin fin y una orden que montar&iacute;a el logotipo con nueve letras</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(9887, i)} of code, {cif(6497, i)} of data "
                          f"&middot; {cif(598, i)} routines &middot; commented "
                          f"to <b>50.9%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(9887, i)} de c&oacute;digo, {cif(6497, i)} de datos "
                          f"&middot; {cif(598, i)} rutinas &middot; comentado "
                          f"al <b>50,9 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; the decompressed graphics and the title read from the ROM "
               "are byte for byte its VRAM, and the eleven sounds come from running its own sound task.",
            es="El cartucho ejecutado por nuestro propio emulador; los gr&aacute;ficos descomprimidos y el "
               "t&iacute;tulo le&iacute;dos de la ROM son byte a byte su VRAM, y los once sonidos salen de ejecutar "
               "su propia tarea de sonido.",
        ),
    ),
    dict(
        clave="quinpl",
        grupo="bit2",
        titulo="Quinpl",
        anio=1988,
        repo="https://github.com/antxiko/Quinpl-disassembly",
        web="https://antxiko.github.io/Quinpl-disassembly/",
        meta=dict(
            en="Bit&sup2; &middot; MSX2 &middot; 256 KB MegaROM (ASCII 8 KB), and its MSX2+ disk version",
            es="Bit&sup2; &middot; MSX2 &middot; MegaROM de 256 KB (ASCII 8 KB), y su versi&oacute;n en disco para MSX2+",
        ),
        claim=dict(
            en="A kid against bored gods who want to turn him into a frog: 52 stages of throwing stakes that stick in "
               "the wall, climbing on them and breaking it. The cartridge and the MSX2+ disk, both taken apart and "
               "rebuilt byte for byte: the 52 stages built by the game, its demos and bosses played in GIF, the 13 "
               "songs in PSG and MSX-MUSIC identical to openMSX, the disk&rsquo;s SCREEN 12 pictures and the routine "
               "by routine table between both, and what they hide: the titles and a picture of <b>Nyancle</b>, "
               "Bit&sup2;&rsquo;s other game, demos that read code instead of input, and the code it shares with "
               "Konami&rsquo;s <b>Gryzor</b>, discovered by Manuel Pazos.",
            es="Un chaval contra unos dioses aburridos que lo quieren convertir en rana: 52 fases de lanzar estacas "
               "que se clavan en la pared, subirse encima y romperla. El cartucho y el disco para MSX2+, desmontados "
               "y rehechos byte a byte los dos: las 52 fases montadas por el juego, sus demos y jefes jugados en GIF, "
               "las 13 canciones en PSG y MSX-MUSIC id&eacute;nticas a openMSX, las im&aacute;genes de SCREEN 12 del "
               "disco y la tabla rutina a rutina entre los dos, y lo que esconden: los letreros y una imagen de "
               "<b>Nyancle</b>, el otro juego de Bit&sup2;, demos que leen c&oacute;digo en vez de pulsaciones, y el "
               "c&oacute;digo que comparte con el <b>Gryzor</b> de Konami, que descubri&oacute; Manuel Pazos.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(29367, i)} of code, {cif(101705, i)} of data "
                          f"&middot; {cif(1860, i)} routines &middot; commented "
                          f"to <b>40.0%</b> &middot; disk: 24 modules, <b>42.3%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(29367, i)} de c&oacute;digo, {cif(101705, i)} de datos "
                          f"&middot; {cif(1860, i)} rutinas &middot; comentado "
                          f"al <b>40,0 %</b> &middot; disco: 24 m&oacute;dulos, <b>42,3 %</b>"),
        ),
        nota=dict(
            en="The cartridge and the disk run by our own emulator; the 26 songs and the disk&rsquo;s 32 pieces give "
               "the same registers as openMSX on every frame, and its four intro pictures are byte for byte "
               "openMSX&rsquo;s VRAM.",
            es="El cartucho y el disco ejecutados por nuestro propio emulador; las 26 canciones y las 32 piezas del "
               "disco dan los mismos registros que openMSX en todos los cuadros, y sus cuatro im&aacute;genes de la "
               "introducci&oacute;n son byte a byte la VRAM de openMSX.",
        ),
    ),
    dict(
        clave="nyancle",
        grupo="bit2",
        titulo="Nyancle Racing",
        anio=1988,
        repo="https://github.com/antxiko/NyancleRacing-disassembly",
        web="https://antxiko.github.io/NyancleRacing-disassembly/",
        meta=dict(
            en="Bit&sup2; / Matsushita &middot; MSX2 &middot; 720 KB disk (own loader)",
            es="Bit&sup2; / Matsushita &middot; MSX2 &middot; disquete de 720 KB (carga propia)",
        ),
        claim=dict(
            en="Hovercraft races on Famicle Island: five races of three legs, doors to choose a route, pits with a "
               "shop and a hospital, and sweets to pay with. The whole disk taken apart and rebuilt byte for byte: "
               "every one of its 1,440 sectors with an owner, the 15 courses drawn by the game&rsquo;s own routine, "
               "the songs in PSG and MSX-MUSIC identical to openMSX, games played in GIF, every text translated, the "
               "copy protection of sector 0x0E, a debug leftover, two bugs, and what it shares with <b>Quinpl</b>, "
               "Bit&sup2;&rsquo;s other 1988 game.",
            es="Carreras de aerodeslizadores en la isla Famicle: cinco carreras de tres tramos, puertas para elegir "
               "camino, boxes con tienda y hospital, y caramelos para pagar. El disquete entero desmontado y rehecho "
               "byte a byte: cada uno de sus 1.440 sectores con due&ntilde;o, los 15 circuitos dibujados por la "
               "propia rutina del juego, las canciones en PSG y MSX-MUSIC id&eacute;nticas a openMSX, partidas "
               "jugadas en GIF, todos los textos traducidos, la protecci&oacute;n del sector 0x0E, un resto de "
               "depuraci&oacute;n, dos fallos, y lo que comparte con <b>Quinpl</b>, el otro juego de Bit&sup2; de "
               "1988.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(50176, i)} bytes in 9 modules &middot; <b>0</b> unexplained "
                          f"&middot; rebuilds the disk <b>byte for byte</b> &middot; "
                          f"{cif(28490, i)} of code, {cif(21686, i)} of data "
                          f"&middot; {cif(1656, i)} routines &middot; commented "
                          f"to <b>41.4%</b> &middot; 1,440 sectors, all with an owner"),
            es=lambda i: (f"{cif(50176, i)} bytes en 9 m&oacute;dulos &middot; <b>0</b> sin explicar "
                          f"&middot; rehace el disco <b>byte a byte</b> &middot; "
                          f"{cif(28490, i)} de c&oacute;digo, {cif(21686, i)} de datos "
                          f"&middot; {cif(1656, i)} rutinas &middot; comentado "
                          f"al <b>41,4 %</b> &middot; 1.440 sectores, todos con due&ntilde;o"),
        ),
        nota=dict(
            en="The disk run by our own emulator; its 56 song recordings give the same PSG and OPLL registers as "
               "openMSX on every frame, and the first leg&rsquo;s screen and the title picture are byte for byte "
               "openMSX&rsquo;s VRAM.",
            es="El disquete ejecutado por nuestro propio emulador; sus 56 grabaciones de canciones dan los mismos "
               "registros del PSG y del OPLL que openMSX en todos los cuadros, y la pantalla del primer tramo y la "
               "imagen del t&iacute;tulo son byte a byte la VRAM de openMSX.",
        ),
    ),
    dict(
        clave="mutanzone",
        grupo="opera",
        titulo="Mutan Zone",
        anio=1989,
        repo="https://github.com/antxiko/MutanZone-disassembly",
        web="https://antxiko.github.io/MutanZone-disassembly/",
        meta=dict(
            en="Opera Soft &middot; MSX &middot; two-sided cassette tape",
            es="Opera Soft &middot; MSX &middot; cinta de cassette de dos caras",
        ),
        claim=dict(
            en="A soldier against the mutants on side A and a flying bike with missiles and bombs on side B: both "
               "sides of the tape taken apart and rebuilt byte for byte. Both levels drawn whole from their data, "
               "every object sprite, the four songs identical to openMSX, the demo Opera recorded on the tape played "
               "in GIF, the shooting minigame and the 3D maze of the title screens (which decide how many lives you "
               "start with), and two keyboard cheats: <b>CHARLY</b> and <b>EGOS</b>.",
            es="Un soldado contra los mutantes en la cara A y una aeromoto con misiles y bombas en la cara B: las dos "
               "caras de la cinta desmontadas y rehechas byte a byte. Los dos niveles enteros dibujados desde sus "
               "datos, todos los dibujos de los objetos, las cuatro m&uacute;sicas id&eacute;nticas a openMSX, la "
               "demo que Opera grab&oacute; en la cinta en GIF, el minijuego de tiro y el laberinto en 3D de las "
               "presentaciones (que deciden con cu&aacute;ntas vidas se empieza) y dos trucos de teclado: "
               "<b>CHARLY</b> y <b>EGOS</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(111109, i)} bytes in 5 listings &middot; <b>0</b> unexplained "
                          f"&middot; rebuilds both tapes <b>byte for byte</b> &middot; "
                          f"{cif(27595, i)} of code, {cif(83514, i)} of data "
                          f"&middot; {cif(2492, i)} routines and labels &middot; commented "
                          f"to <b>42.0%</b>"),
            es=lambda i: (f"{cif(111109, i)} bytes en 5 listados &middot; <b>0</b> sin explicar "
                          f"&middot; rehace las dos cintas <b>byte a byte</b> &middot; "
                          f"{cif(27595, i)} de c&oacute;digo, {cif(83514, i)} de datos "
                          f"&middot; {cif(2492, i)} rutinas y etiquetas &middot; comentado "
                          f"al <b>42,0 %</b>"),
        ),
        nota=dict(
            en="The tape run by our own emulator, real loader included; the four songs give the same PSG registers "
               "as openMSX on every frame, the whole VRAM of the demo and of the part 2 game is byte for byte "
               "openMSX&rsquo;s, and every sprite, screen and level matches what the game&rsquo;s own code paints.",
            es="La cinta ejecutada por nuestro propio emulador, cargador de verdad incluido; las cuatro m&uacute;sicas "
               "dan los mismos registros del PSG que openMSX en todos los cuadros, la VRAM entera de la demo y de la "
               "partida de la parte 2 es byte a byte la de openMSX, y cada dibujo, pantalla y nivel coincide con lo "
               "que pinta el propio c&oacute;digo del juego.",
        ),
    ),
    dict(
        clave="tetrisbps",
        grupo="bps",
        titulo="Tetris",
        anio=1988,
        repo="https://github.com/antxiko/TetrisBPS-disassembly",
        web="https://antxiko.github.io/TetrisBPS-disassembly/",
        meta=dict(
            en="Bullet-Proof Software &middot; MSX2 &middot; 128 KB cartridge",
            es="Bullet-Proof Software &middot; MSX2 &middot; cartucho de 128 KB",
        ),
        claim=dict(
            en="Bullet-Proof Software's Tetris: six rounds of ten stages of 25 lines, garbage rows and Saint Basil's "
               "Cathedral at the end of each round. A program written in C that copies itself into RAM and a Goblin "
               "Sound engine with <b>two arrangements of every song</b>, for MSX-MUSIC and for the PSG. The whole ROM "
               "rebuilt byte for byte, the 7 songs in both versions identical to openMSX, games in GIF, every picture "
               "from the ROM, a hidden sound test and a demo that records your last game.",
            es="El Tetris de Bullet-Proof Software: seis rondas de diez fases de 25 l&iacute;neas, filas de basura y "
               "la catedral de San Basilio al acabar cada ronda. Un programa escrito en C que se copia a la RAM y un "
               "motor de Goblin Sound con <b>dos arreglos de cada canci&oacute;n</b>, para MSX-MUSIC y para el PSG. "
               "La ROM entera rehecha byte a byte, las 7 canciones en las dos versiones id&eacute;nticas a openMSX, "
               "partidas en GIF, todos los dibujos sacados de la ROM, una prueba de sonido escondida y una "
               "demostraci&oacute;n que se graba con la &uacute;ltima partida.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes in 15 listings &middot; <b>0</b> unexplained "
                          f"&middot; rebuilds the ROM <b>byte for byte</b> &middot; "
                          f"{cif(22816, i)} of code, {cif(108256, i)} of data "
                          f"&middot; {cif(1086, i)} routines and labels &middot; commented "
                          f"to <b>40.4%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes en 15 listados &middot; <b>0</b> sin explicar "
                          f"&middot; rehace la ROM <b>byte a byte</b> &middot; "
                          f"{cif(22816, i)} de c&oacute;digo, {cif(108256, i)} de datos "
                          f"&middot; {cif(1086, i)} rutinas y etiquetas &middot; comentado "
                          f"al <b>40,4 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; the music gives the same PSG and OPLL registers as openMSX "
               "on every frame in all 14 versions, the four screens decoded from the ROM match the VRAM the game "
               "leaves, and the demo&rsquo;s screen 600 frames in is byte for byte openMSX&rsquo;s.",
            es="El cartucho ejecutado por nuestro propio emulador; la m&uacute;sica da los mismos registros del PSG "
               "y del OPLL que openMSX en todos los cuadros de las 14 versiones, las cuatro pantallas sacadas de la "
               "ROM coinciden con la VRAM que deja el juego, y la pantalla de la demostraci&oacute;n a los 600 "
               "cuadros es byte a byte la de openMSX.",
        ),
    ),
    dict(
        clave="nuclearbowls",
        grupo="zigurat",
        titulo="Nuclear Bowls",
        anio=1986,
        repo="https://github.com/antxiko/NuclearBowls-disassembly",
        web="https://antxiko.github.io/NuclearBowls-disassembly/",
        meta=dict(
            en="Diabolic / Zigurat &middot; MSX &middot; cassette tape",
            es="Diabolic / Zigurat &middot; MSX &middot; cinta de cassette",
        ),
        claim=dict(
            en="Bowls has to mend the reactor of a nuclear power plant before the clock runs out: the whole tape taken "
               "apart and rebuilt byte for byte, from the BASIC loader to its eight machine code files. The map of the "
               "45 rooms built by the game itself, every sprite and the 143 room drawings, the music identical to "
               "openMSX, the voice the loading speaks, and the whole way to the end: which object opens what, the "
               "lift, the reactor and the <b>eight switches</b> with their random combination.",
            es="Bowls tiene que arreglar el reactor de una central nuclear antes de que se acabe el reloj: la cinta "
               "entera desmontada y rehecha byte a byte, del cargador en BASIC a sus ocho ficheros de c&oacute;digo "
               "m&aacute;quina. El mapa de las 45 salas montado por el propio juego, todos los sprites y los 143 "
               "dibujos de las salas, la m&uacute;sica id&eacute;ntica a openMSX, la voz que dice la carga y el camino "
               "entero hasta el final: qu&eacute; objeto abre qu&eacute;, el ascensor, el reactor y los <b>ocho "
               "interruptores</b> con su combinaci&oacute;n al azar.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(59798, i)} bytes in 8 listings &middot; <b>0</b> unexplained "
                          f"&middot; rebuilds the tape <b>byte for byte</b> &middot; "
                          f"{cif(7709, i)} of code, {cif(52089, i)} of data "
                          f"&middot; {cif(747, i)} routines and labels &middot; commented "
                          f"to <b>76.3%</b>"),
            es=lambda i: (f"{cif(59798, i)} bytes en 8 listados &middot; <b>0</b> sin explicar "
                          f"&middot; rehace la cinta <b>byte a byte</b> &middot; "
                          f"{cif(7709, i)} de c&oacute;digo, {cif(52089, i)} de datos "
                          f"&middot; {cif(747, i)} rutinas y etiquetas &middot; comentado "
                          f"al <b>76,3 %</b>"),
        ),
        nota=dict(
            en="The tape run by our own emulator with the machine&rsquo;s real BIOS; the music gives the same PSG "
               "registers as openMSX on every frame, the whole VRAM of the game is byte for byte openMSX&rsquo;s, the "
               "pace of the loop matches within 1%, and every room drawing matches what the game&rsquo;s own code "
               "paints.",
            es="La cinta ejecutada por nuestro propio emulador con la BIOS de verdad de la m&aacute;quina; la "
               "m&uacute;sica da los mismos registros del PSG que openMSX en todos los cuadros, la VRAM entera de la "
               "partida es byte a byte la de openMSX, el ritmo del bucle coincide dentro del 1 % y cada dibujo de las "
               "salas coincide con lo que pinta el propio c&oacute;digo del juego.",
        ),
    ),
    dict(
        clave="choroq",
        grupo="msx-exclusive",
        titulo="Choro Q",
        anio=1984,
        repo="https://github.com/antxiko/ChoroQ-disassembly",
        web="https://antxiko.github.io/ChoroQ-disassembly/",
        meta=dict(
            en="Taito (licensed by Takara) &middot; MSX &middot; 16 KB cartridge",
            es="Taito (con licencia de Takara) &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="A Choro Q toy car on four floors, pushing another car&rsquo;s parts off the edges so they fall and get "
               "built in order. Every round drawn whole by the cartridge, every sprite with who puts it, the tunes "
               "through its own engine, a car built in GIF, the round select (<b>C + Q + digit</b>) and a "
               "<code>ret</code> that runs through the sprite drawings and comes back unharmed.",
            es="Un cochecito Choro Q por cuatro pisos, empujando desde los bordes las piezas de otro coche para que "
               "caigan y se monten en orden. Todas las rondas pintadas enteras por el cartucho, todos los dibujos con "
               "qui&eacute;n los pone, las m&uacute;sicas por su propio motor, un coche montado en GIF, la "
               "elecci&oacute;n de ronda (<b>C + Q + cifra</b>) y un <code>ret</code> que pasa por los dibujos de los "
               "sprites y vuelve sin da&ntilde;o.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained &middot; rebuilds the ROM "
                          f"<b>byte for byte</b> &middot; {cif(10386, i)} of code, {cif(5998, i)} of data "
                          f"&middot; {cif(627, i)} routines and labels &middot; commented to <b>55.3%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar &middot; rehace la ROM "
                          f"<b>byte a byte</b> &middot; {cif(10386, i)} de c&oacute;digo, {cif(5998, i)} de datos "
                          f"&middot; {cif(627, i)} rutinas y etiquetas &middot; comentado al <b>55,3 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator: the title and round 1 VRAM match openMSX&rsquo;s byte for byte "
               "on screen, and the in-game tune&rsquo;s PSG writes match openMSX&rsquo;s burst for burst.",
            es="El cartucho ejecutado por nuestro propio emulador: la VRAM del t&iacute;tulo y de la ronda 1 es byte a "
               "byte la de openMSX en lo que se ve, y las escrituras al PSG de la m&uacute;sica de la partida "
               "coinciden r&aacute;faga a r&aacute;faga con las de openMSX.",
        ),
    ),
    dict(
        clave="butamaru",
        grupo="hal",
        titulo="Butamaru Pants",
        anio=1983,
        repo="https://github.com/antxiko/ButamaruPants-disassembly",
        web="https://antxiko.github.io/ButamaruPants-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 8 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="A little pig with a dustpan catches the eggs some imps drop from the clouds: the exact rules, the nine rounds and "
               "every character moving. Plus <b>a secret two-letter code at 500,000 points, and an enemy that grows until it can "
               "no longer be jumped</b>.",
            es="Un cerdito con un recogedor coge los huevos que unos diablillos tiran desde las nubes: las reglas exactas, las nueve "
               "rondas y todos los personajes en movimiento. Y <b>un c&oacute;digo secreto de dos letras a los 500.000 puntos, y un "
               "enemigo que crece hasta que ya no se puede saltar</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5442, i)} of code and {cif(2750, i)} of data "
                          f"&middot; {cif(387, i)} routines &middot; commented "
                          f"to <b>51.9%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5442, i)} de c&oacute;digo y {cif(2750, i)} de datos "
                          f"&middot; {cif(387, i)} rutinas &middot; comentado "
                          f"al <b>51,9 %</b>"),
        ),
        nota=dict(
            en="The graphics decompressed from the ROM match the video memory of the cartridge running in our own emulator; the GIFs "
               "are played with the keys and the sounds come from running its own sound engine.",
            es="Los gr&aacute;ficos descomprimidos desde la ROM coinciden con la memoria de v&iacute;deo del cartucho en nuestro "
               "propio emulador; los GIF est&aacute;n jugados con las teclas y los sonidos salen de ejecutar su propio motor.",
        ),
    ),
    dict(
        clave="dragonattack",
        grupo="hal",
        titulo="Dragon Attack",
        anio=1983,
        repo="https://github.com/antxiko/DragonAttack-disassembly",
        web="https://antxiko.github.io/DragonAttack-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 8 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="Rows of dragons wind down towards a ship, and split where they are hit: the exact rules and the eight rounds. Plus "
               "<b>a secret two-letter code at 500,000 points, a hidden signature and a way to die with nothing touching the "
               "ship</b>.",
            es="Filas de dragones bajan serpenteando hacia una nave, y se parten por donde se les da: las reglas exactas y las ocho "
               "rondas. Y <b>un c&oacute;digo secreto de dos letras a los 500.000 puntos, una firma escondida y una forma de morir "
               "sin que nada toque la nave</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5916, i)} of code and {cif(2276, i)} of data "
                          f"&middot; {cif(419, i)} routines &middot; commented "
                          f"to <b>50.6%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5916, i)} de c&oacute;digo y {cif(2276, i)} de datos "
                          f"&middot; {cif(419, i)} rutinas &middot; comentado "
                          f"al <b>50,6 %</b>"),
        ),
        nota=dict(
            en="The graphics read from the ROM match the video memory of the cartridge running in our own emulator; the GIFs "
               "are played with the keys and the sounds come from running its own sound engine.",
            es="Los gr&aacute;ficos le&iacute;dos de la ROM coinciden con la memoria de v&iacute;deo del cartucho en nuestro "
               "propio emulador; los GIF est&aacute;n jugados con las teclas y los sonidos salen de ejecutar su propio motor.",
        ),
    ),
    dict(
        clave="fruitsearch",
        grupo="hal",
        titulo="Fruit Search",
        anio=1983,
        repo="https://github.com/antxiko/FruitSearch-disassembly",
        web="https://antxiko.github.io/FruitSearch-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 8 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="Mastermind with fruit: guess which one each girl brought back from the hotel. Whole games played, every figure and "
               "the full demo. Plus <b>a trackball it never mentions, and a first game with only 127 deals</b>.",
            es="Un Mastermind con frutas: hay que adivinar cu&aacute;l ha tra&iacute;do cada chica del hotel. Partidas enteras, todas "
               "las figuras y la presentaci&oacute;n completa. Y <b>una bola de la que no dice nada, y una primera partida con solo "
               "127 repartos</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5196, i)} of code and {cif(2996, i)} of data "
                          f"&middot; {cif(367, i)} routines &middot; commented "
                          f"to <b>51.8%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5196, i)} de c&oacute;digo y {cif(2996, i)} de datos "
                          f"&middot; {cif(367, i)} rutinas &middot; comentado "
                          f"al <b>51,8 %</b>"),
        ),
        nota=dict(
            en="The title and the boards drawn from the ROM match, tile by tile, the ones the cartridge paints in our own emulator; "
               "the GIFs are played with the keys or the trackball, and the sounds come from running its own sound engine.",
            es="El t&iacute;tulo y los tableros dibujados desde la ROM coinciden, casilla a casilla, con los que pinta el cartucho en "
               "nuestro propio emulador; los GIF est&aacute;n jugados con las teclas o con la bola, y los sonidos salen de ejecutar "
               "su propio motor.",
        ),
    ),
    dict(
        clave="spacemazeattack",
        grupo="hal",
        titulo="Space Maze Attack",
        anio=1983,
        repo="https://github.com/antxiko/SpaceMazeAttack-disassembly",
        web="https://antxiko.github.io/SpaceMazeAttack-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 8 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="A ship looks for the way out of sixteen mazes with no edges: the whole maps with their shortest route, every figure "
               "and how an MSX scrolls four pixels at a time. Plus <b>a signature hidden in the header, and an extra ship that "
               "goes missing at 100,000 points</b>.",
            es="Una nave busca la salida de diecis&eacute;is laberintos sin bordes: los mapas enteros con su camino m&aacute;s corto, "
               "todas las figuras y c&oacute;mo un MSX mueve la pantalla de cuatro en cuatro puntos. Y <b>una firma escondida en la "
               "cabecera, y una nave extra que falta a los 100.000 puntos</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(4485, i)} of code and {cif(3707, i)} of data "
                          f"&middot; {cif(202, i)} routines &middot; commented "
                          f"to <b>50.2%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(4485, i)} de c&oacute;digo y {cif(3707, i)} de datos "
                          f"&middot; {cif(202, i)} rutinas &middot; comentado "
                          f"al <b>50,2 %</b>"),
        ),
        nota=dict(
            en="The title and the sixteen rounds drawn from the ROM match, tile by tile, the ones the cartridge paints in our own emulator; "
               "the GIFs are played with the keys or the trackball, and the sounds come from running its own sound engine.",
            es="El t&iacute;tulo y las diecis&eacute;is rondas dibujados desde la ROM coinciden, casilla a casilla, con lo que pinta el cartucho en "
               "nuestro propio emulador; los GIF est&aacute;n jugados con las teclas o con la bola, y los sonidos salen de ejecutar "
               "su propio motor.",
        ),
    ),
    dict(
        clave="picturepuzzle",
        grupo="hal",
        titulo="Picture Puzzle",
        anio=1983,
        repo="https://github.com/antxiko/PicturePuzzle-disassembly",
        web="https://antxiko.github.io/PicturePuzzle-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 8 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="A sliding puzzle with six pictures: how it scrambles, how it knows it is solved and how the drawings fit in. Plus "
               "<b>the way to solve it in one move, and the hour that ends the game without warning</b>.",
            es="Un rompecabezas de piezas que se deslizan, con seis cuadros: c&oacute;mo se desordena, c&oacute;mo sabe que est&aacute; "
               "resuelto y c&oacute;mo caben los dibujos. Y <b>la manera de resolverlo en un movimiento, y la hora que acaba la "
               "partida sin avisar</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(4225, i)} of code and {cif(3967, i)} of data "
                          f"&middot; {cif(306, i)} routines &middot; commented "
                          f"to <b>50.3%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(4225, i)} de c&oacute;digo y {cif(3967, i)} de datos "
                          f"&middot; {cif(306, i)} rutinas &middot; comentado "
                          f"al <b>50,3 %</b>"),
        ),
        nota=dict(
            en="The pictures unpacked from the ROM match the video memory of the cartridge running in our own emulator; the GIFs are "
               "played with the keys and the sounds come from running its own sound engine.",
            es="Los cuadros desempaquetados desde la ROM coinciden con la memoria de v&iacute;deo del cartucho en nuestro propio "
               "emulador; los GIF est&aacute;n jugados con las teclas y los sonidos salen de ejecutar su propio motor.",
        ),
    ),
    dict(
        clave="heavyboxing",
        grupo="hal",
        titulo="Heavy Boxing",
        anio=1983,
        repo="https://github.com/antxiko/HeavyBoxing-disassembly",
        web="https://antxiko.github.io/HeavyBoxing-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 8 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="Two boxers, twelve rounds and a ring in perspective: what a punch costs, when a man goes down and how the computer "
               "decides. Plus <b>a hidden difficulty in the menu arrow, and fights won on points by whoever landed fewer "
               "punches</b>.",
            es="Dos boxeadores, doce asaltos y un ring en perspectiva: lo que cuesta pegar, cu&aacute;ndo se cae uno al suelo y "
               "c&oacute;mo decide el ordenador. Y <b>una dificultad escondida en la flecha del men&uacute;, y combates que gana "
               "a los puntos el que menos ha pegado</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(4946, i)} of code and {cif(3246, i)} of data "
                          f"&middot; {cif(364, i)} routines &middot; commented "
                          f"to <b>55.6%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(4946, i)} de c&oacute;digo y {cif(3246, i)} de datos "
                          f"&middot; {cif(364, i)} rutinas &middot; comentado "
                          f"al <b>55,6 %</b>"),
        ),
        nota=dict(
            en="The graphics decompressed from the ROM match the video memory of the cartridge running in our own emulator; the GIFs "
               "are played with the keys and the sounds come from running its own sound engine.",
            es="Los gr&aacute;ficos descomprimidos desde la ROM coinciden con la memoria de v&iacute;deo del cartucho en nuestro "
               "propio emulador; los GIF est&aacute;n jugados con las teclas y los sonidos salen de ejecutar su propio motor.",
        ),
    ),
    dict(
        clave="superbilliards",
        grupo="hal",
        titulo="Super Billiards",
        anio=1983,
        repo="https://github.com/antxiko/SuperBilliards-disassembly",
        web="https://antxiko.github.io/SuperBilliards-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 8 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="A cartridge that holds a BASIC program with fourteen new commands in machine code: the whole of it, line by line, and "
               "the physics of the balls reproduced frame by frame. Plus <b>a number that restarts the computer, and the name of "
               "S.Iwata in the credits</b>.",
            es="Un cartucho que lleva un programa en BASIC con catorce &oacute;rdenes nuevas en c&oacute;digo m&aacute;quina: entero, "
               "l&iacute;nea a l&iacute;nea, y la f&iacute;sica de las bolas reproducida cuadro a cuadro. Y <b>un n&uacute;mero que "
               "reinicia el ordenador, y el nombre de S.Iwata entre los autores</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(4207, i)} of code and {cif(3985, i)} of data "
                          f"&middot; {cif(276, i)} routines &middot; commented "
                          f"to <b>54.2%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(4207, i)} de c&oacute;digo y {cif(3985, i)} de datos "
                          f"&middot; {cif(276, i)} rutinas &middot; comentado "
                          f"al <b>54,2 %</b>"),
        ),
        nota=dict(
            en="The table drawn from the ROM matches the one the cartridge paints in our own emulator, which boots the MSX's own BASIC, "
               "and three whole shots match our rewritten physics frame by frame; the GIFs are played with the keys or the trackball.",
            es="La mesa dibujada desde la ROM coincide con la que pinta el cartucho en nuestro propio emulador, que arranca con el BASIC "
               "del MSX, y tres tiros enteros coinciden cuadro a cuadro con la f&iacute;sica reescrita; los GIF est&aacute;n jugados "
               "con las teclas o con un trackball.",
        ),
    ),
    dict(
        clave="supersnake",
        grupo="hal",
        titulo="Super Snake",
        anio=1983,
        repo="https://github.com/antxiko/SuperSnake-disassembly",
        web="https://antxiko.github.io/SuperSnake-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 8 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="A snake that never stops growing, boxes of points that run away and sixty seconds: the exact rules and everything you "
               "can eat. Plus <b>a skull you can see coming if you keep count, and a luck that comes from reading the MSX's own "
               "ROM</b>.",
            es="Una serpiente que no para de crecer, cajas de puntos que huyen y sesenta segundos: las reglas exactas y todo lo que se "
               "come. Y <b>una calavera que se puede ver venir si se lleva la cuenta, y una suerte que sale de leer la ROM del "
               "propio MSX</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5827, i)} of code and {cif(2365, i)} of data "
                          f"&middot; {cif(322, i)} routines &middot; commented "
                          f"to <b>55.2%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5827, i)} de c&oacute;digo y {cif(2365, i)} de datos "
                          f"&middot; {cif(322, i)} rutinas &middot; comentado "
                          f"al <b>55,2 %</b>"),
        ),
        nota=dict(
            en="The graphics read from the ROM match the video memory of the cartridge running in our own emulator; the GIFs "
               "are played with the keys and the sounds come from running its own sound engine.",
            es="Los gr&aacute;ficos le&iacute;dos de la ROM coinciden con la memoria de v&iacute;deo del cartucho en nuestro "
               "propio emulador; los GIF est&aacute;n jugados con las teclas y los sonidos salen de ejecutar su propio motor.",
        ),
    ),
    dict(
        clave="stepup",
        grupo="hal",
        titulo="Step Up",
        anio=1983,
        repo="https://github.com/antxiko/StepUp-disassembly",
        web="https://antxiko.github.io/StepUp-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 8 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="A robot climbs ten floors of ladders to the saucer waiting at the top: how a building goes up from 13 bytes, the "
               "eleven rounds and everything that moves. Plus <b>a secret two-letter code at 500,000 points, and the jump nobody "
               "tells you about</b>.",
            es="Un robot sube diez pisos de escaleras hasta la nave que lo espera arriba: c&oacute;mo se levanta un edificio con 13 "
               "bytes, las once rondas y todo lo que se mueve. Y <b>un c&oacute;digo secreto de dos letras a los 500.000 puntos, y "
               "el salto que nadie explica</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5980, i)} of code and {cif(2212, i)} of data "
                          f"&middot; {cif(451, i)} routines &middot; commented "
                          f"to <b>51.7%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5980, i)} de c&oacute;digo y {cif(2212, i)} de datos "
                          f"&middot; {cif(451, i)} rutinas &middot; comentado "
                          f"al <b>51,7 %</b>"),
        ),
        nota=dict(
            en="The buildings drawn from the ROM match, byte for byte, the ones the cartridge puts up in our own emulator; the GIFs "
               "are played with the keys and the sounds come from running its own sound engine. The cartridge says MARVEL SOFT/TAKARA "
               "and never mentions HAL.",
            es="Los edificios dibujados desde la ROM coinciden, byte a byte, con los que levanta el cartucho en nuestro propio "
               "emulador; los GIF est&aacute;n jugados con las teclas y los sonidos salen de ejecutar su propio motor. El cartucho dice "
               "MARVEL SOFT/TAKARA y no nombra a HAL.",
        ),
    ),
    dict(
        clave="cuestar",
        grupo="hal",
        titulo="Cue Star",
        anio=1984,
        repo="https://github.com/antxiko/CueStar-disassembly",
        web="https://antxiko.github.io/CueStar-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 8 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="A game of pairs for learning to read kanji, on the four sides of a block floating in space: the exact rules, the 40 "
               "kanji with their reading and meaning, and how the computer plays. Plus <b>the one instruction that stops it working "
               "on an MSX2</b>.",
            es="Un juego de parejas para aprender a leer kanji, en las cuatro caras de un bloque que flota en el espacio: las reglas "
               "exactas, los 40 kanji con su lectura y su traducci&oacute;n, y c&oacute;mo juega el ordenador. Y <b>la "
               "&uacute;nica instrucci&oacute;n que hace que no funcione en un MSX2</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(4434, i)} of code and {cif(3758, i)} of data "
                          f"&middot; {cif(309, i)} routines &middot; commented "
                          f"to <b>54.4%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(4434, i)} de c&oacute;digo y {cif(3758, i)} de datos "
                          f"&middot; {cif(309, i)} rutinas &middot; comentado "
                          f"al <b>54,4 %</b>"),
        ),
        nota=dict(
            en="The drawings decompressed from the ROM match the video memory of the cartridge running in our own emulator; the GIFs "
               "are played with the keys and the sounds come from running its own sound engine.",
            es="Los dibujos descomprimidos desde la ROM coinciden con la memoria de v&iacute;deo del cartucho en nuestro propio "
               "emulador; los GIF est&aacute;n jugados con las teclas y los sonidos salen de ejecutar su propio motor.",
        ),
    ),
    dict(
        clave="balance",
        grupo="hal",
        titulo="Balance",
        anio=1984,
        repo="https://github.com/antxiko/Balance-disassembly",
        web="https://antxiko.github.io/Balance-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 8 KB cartridge, two versions",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 8 KB, dos versiones",
        ),
        claim=dict(
            en="Ten scales with a missing digit and a train about to drive over them: the whole rules, the ten rounds, and both versions "
               "of the cartridge compared instruction by instruction. Plus <b>the one that beeps ten times when switched on because it "
               "fails its own test, and the digit that is always there</b>.",
            es="Diez balanzas a las que les falta una cifra y un tren que va a pasar por encima: las reglas enteras, las diez rondas y las "
               "dos versiones del cartucho comparadas instrucci&oacute;n a instrucci&oacute;n. Y <b>la que pita diez veces al encenderla "
               "porque no pasa su propia prueba, y la cifra que siempre est&aacute; ah&iacute;</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5601, i)} of code and {cif(2591, i)} of data "
                          f"&middot; {cif(393, i)} routines &middot; commented "
                          f"to <b>52.1%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5601, i)} de c&oacute;digo y {cif(2591, i)} de datos "
                          f"&middot; {cif(393, i)} rutinas &middot; comentado "
                          f"al <b>52,1 %</b>"),
        ),
        nota=dict(
            en="The title, the whole world of each round, its colours and the 51 sprites drawn from the ROM match what the cartridge paints "
               "in our own emulator; the GIFs are played with the keys by a program that follows the rules in the listing.",
            es="El t&iacute;tulo, el mundo entero de cada ronda, sus colores y los 51 sprites dibujados desde la ROM coinciden con lo que "
               "pinta el cartucho en nuestro propio emulador; los GIF los juega con las teclas un programa que sigue las reglas del "
               "listado.",
        ),
    ),
    dict(
        clave="karamaru",
        grupo="hal",
        titulo="Karamaru Chindou-chuu",
        anio=1984,
        repo="https://github.com/antxiko/KaramaruChindouchuu-disassembly",
        web="https://antxiko.github.io/KaramaruChindouchuu-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 16 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="A crow goes all the way around Japan, prefecture by prefecture, and the game does not say where they are. All 47 are "
               "here, with their screen, their capital and what they are famous for, translated. Plus <b>a visit that counts twice and "
               "a tune with a voice that does not know how to end</b>.",
            es="Un cuervo da la vuelta a Jap&oacute;n, provincia a provincia, y el juego no dice d&oacute;nde est&aacute;n. Aqu&iacute; "
               "van las 47, con su pantalla, su capital y lo que las hace famosas, traducido. Y <b>una visita que cuenta dos veces y "
               "una m&uacute;sica con una voz que no sabe acabar</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5564, i)} of code and {cif(10820, i)} of data "
                          f"&middot; {cif(336, i)} routines &middot; commented "
                          f"to <b>53.7%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5564, i)} de c&oacute;digo y {cif(10820, i)} de datos "
                          f"&middot; {cif(336, i)} rutinas &middot; comentado "
                          f"al <b>53,7 %</b>"),
        ),
        nota=dict(
            en="The title screen, the map and the landing pages drawn from the ROM match the ones the cartridge paints in our own "
               "emulator, and the full round of 47 was played in a single game, with the keys.",
            es="La portada, el mapa y las p&aacute;ginas de llegada dibujados desde la ROM coinciden con los que pinta el cartucho en "
               "nuestro propio emulador, y la vuelta entera a las 47 est&aacute; jugada de una vez, con las teclas.",
        ),
    ),
    dict(
        clave="oyoidetango",
        grupo="hal",
        titulo="Oyoide Tango",
        anio=1984,
        repo="https://github.com/antxiko/OyoideTango-disassembly",
        web="https://antxiko.github.io/OyoideTango-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 8 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="A crocodile that learns English by biting it: the whole rules and <b>the 161 words it carries, in English and "
               "Japanese</b>, subject by subject. Plus <b>why it can only be played on a Japanese MSX, and the trackball it does not "
               "mention</b>.",
            es="Un cocodrilo que aprende ingl&eacute;s a mordiscos: las reglas enteras y <b>las 161 palabras que lleva dentro, en "
               "ingl&eacute;s, japon&eacute;s y castellano</b>, tema a tema. Y <b>por qu&eacute; solo se puede jugar en un MSX "
               "japon&eacute;s, y la bola que no anuncia</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5430, i)} of code and {cif(2762, i)} of data "
                          f"&middot; {cif(400, i)} routines &middot; commented "
                          f"to <b>52.8%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5430, i)} de c&oacute;digo y {cif(2762, i)} de datos "
                          f"&middot; {cif(400, i)} rutinas &middot; comentado "
                          f"al <b>52,8 %</b>"),
        ),
        nota=dict(
            en="The words, extracted from the ROM, match the ones the cartridge unpacks in our own emulator, and so do the title, the "
               "logs, the colours and the sprites; the GIFs are played with the keys by a program that follows the rules in the listing.",
            es="Las palabras sacadas de la ROM coinciden con las que descomprime el cartucho en nuestro propio emulador, y lo mismo el "
               "t&iacute;tulo, los troncos, los colores y los sprites; los GIF los juega con las teclas un programa que sigue las "
               "reglas del listado.",
        ),
    ),
    dict(
        clave="spacetrouble",
        grupo="hal",
        titulo="Space Trouble",
        anio=1984,
        repo="https://github.com/antxiko/SpaceTrouble-disassembly",
        web="https://antxiko.github.io/SpaceTrouble-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 8 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="From one space station to the next, with barely enough energy. The five stages, the paths of the eight enemies drawn "
               "from the ROM and a whole round played. Plus <b>a bug that gives you a round for free and a program that starts in the "
               "middle of the header</b>.",
            es="De una estaci&oacute;n espacial a la siguiente, con la energ&iacute;a justa. Los cinco tramos, los caminos de los ocho "
               "enemigos dibujados desde la ROM y una ronda entera jugada. Y <b>un fallo que regala una ronda y un programa que "
               "empieza en medio de la cabecera</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5600, i)} of code and {cif(2592, i)} of data "
                          f"&middot; {cif(353, i)} routines &middot; commented "
                          f"to <b>56.5%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5600, i)} de c&oacute;digo y {cif(2592, i)} de datos "
                          f"&middot; {cif(353, i)} rutinas &middot; comentado "
                          f"al <b>56,5 %</b>"),
        ),
        nota=dict(
            en="The title screen drawn from the ROM matches the one the cartridge paints in our own emulator, and the station's way in "
               "was tried spot by spot. The round is played with the keys.",
            es="La portada dibujada desde la ROM coincide con la que pinta el cartucho en nuestro propio emulador, y la entrada de la "
               "estaci&oacute;n est&aacute; probada sitio a sitio. La ronda est&aacute; jugada con las teclas.",
        ),
    ),
    dict(
        clave="mrchin",
        grupo="hal",
        titulo="Mr. Chin",
        anio=1984,
        repo="https://github.com/antxiko/MrChin-disassembly",
        web="https://antxiko.github.io/MrChin-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 8 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 8 KB",
        ),
        claim=dict(
            en="Nineteen plates to keep spinning at once, on three floors, while somebody throws wheels and knives from the sides: how "
               "long each plate lasts, the nine rounds and the colour bonuses. Plus <b>why it pays to let a plate fall</b>.",
            es="Diecinueve platos que hay que tener girando a la vez, en tres pisos, mientras alguien tira ruedas y cuchillos desde los "
               "lados: cu&aacute;nto aguanta cada plato, las nueve rondas y los premios por color. Y <b>por qu&eacute; compensa dejar "
               "caer un plato</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(4960, i)} of code and {cif(3232, i)} of data "
                          f"&middot; {cif(351, i)} routines &middot; commented "
                          f"to <b>53.9%</b>"),
            es=lambda i: (f"{cif(8192, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(4960, i)} de c&oacute;digo y {cif(3232, i)} de datos "
                          f"&middot; {cif(351, i)} rutinas &middot; comentado "
                          f"al <b>53,9 %</b>"),
        ),
        nota=dict(
            en="The screens and drawings read from the ROM match the video memory of the cartridge running in our own emulator; the "
               "GIFs are played with the keys and the sounds come from running its own sound engine.",
            es="Las pantallas y los dibujos le&iacute;dos de la ROM coinciden con la memoria de v&iacute;deo del cartucho en nuestro "
               "propio emulador; los GIF est&aacute;n jugados con las teclas y los sonidos salen de ejecutar su propio motor.",
        ),
    ),
    dict(
        clave="rollerball",
        grupo="hal",
        titulo="Roller Ball",
        anio=1984,
        repo="https://github.com/antxiko/RollerBall-disassembly",
        web="https://antxiko.github.io/RollerBall-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 16 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="A pinball table four screens tall in 16 KB: the whole table drawn from the ROM, what each thing on it does and the "
               "physics of the ball reproduced step by step. Plus <b>a trap against copies that writes over the program itself, and "
               "two bugs in the bounces</b>.",
            es="Un pinball de cuatro pantallas de alto en 16 KB: la mesa entera dibujada desde la ROM, lo que hace cada cosa que hay "
               "en ella y la f&iacute;sica de la bola reproducida paso a paso. Y <b>una trampa contra las copias que estropea el "
               "propio programa, y dos fallos en los rebotes</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(8083, i)} of code and {cif(8301, i)} of data "
                          f"&middot; {cif(529, i)} routines &middot; commented "
                          f"to <b>47.8%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(8083, i)} de c&oacute;digo y {cif(8301, i)} de datos "
                          f"&middot; {cif(529, i)} rutinas &middot; comentado "
                          f"al <b>47,8 %</b>"),
        ),
        nota=dict(
            en="The table drawn from the ROM matches the one the cartridge paints in our own emulator, pixel for pixel, and 7,000 "
               "steps of two played games match our rewritten physics; in the GIFs of each target the ball has been placed by hand, "
               "and the page says so.",
            es="La mesa dibujada desde la ROM coincide punto a punto con la que pinta el cartucho en nuestro propio emulador, y 7.000 "
               "pasos de dos partidas jugadas coinciden con la f&iacute;sica reescrita; en los GIF de cada diana la bola se ha puesto "
               "a mano, y la p&aacute;gina lo dice.",
        ),
    ),
    dict(
        clave="tetsuman",
        grupo="hal",
        titulo="Tetsuman",
        anio=1985,
        repo="https://github.com/antxiko/Tetsuman-disassembly",
        web="https://antxiko.github.io/Tetsuman-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 16 KB cartridge, two versions",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 16 KB, dos versiones",
        ),
        claim=dict(
            en="Japanese mahjong against three opponents: <b>the 37 hands it knows, each one scored by the cartridge itself</b>, how the other players think, and both versions compared instruction by instruction. Plus <b>the opponent who slips up and makes you pay, the hand that does not exist in one of the versions, and the -0 fu</b>.",
            es="Mahjong japon&eacute;s contra tres contrarios: <b>las 37 jugadas que conoce, puntuadas por el propio cartucho</b>, c&oacute;mo piensan los otros y las dos versiones comparadas instrucci&oacute;n a instrucci&oacute;n. Y <b>el contrario que falla y te hace pagar a ti, la mano que en una de las versiones no existe, y los -0 fu</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(11762, i)} of code and {cif(4622, i)} of data "
                          f"&middot; {cif(893, i)} routines &middot; commented "
                          f"to <b>51.8%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(11762, i)} de c&oacute;digo y {cif(4622, i)} de datos "
                          f"&middot; {cif(893, i)} rutinas &middot; comentado "
                          f"al <b>51,8 %</b>"),
        ),
        nota=dict(
            en="The title screen, the table, the tiles and their colours drawn from the ROM match what the cartridge paints in our own emulator; the GIFs are played with the keys by a program that knows the rules of mahjong.",
            es="La portada, la mesa, las fichas y sus colores dibujados desde la ROM coinciden con lo que pinta el cartucho en nuestro propio emulador; los GIF los juega con las teclas un programa que sabe jugar al mahjong.",
        ),
    ),
    dict(
        clave="holeinoneext",
        grupo="hal",
        titulo="Hole in One Extension Course",
        anio=1985,
        repo="https://github.com/antxiko/HoleInOneExtensionCourse-disassembly",
        web="https://antxiko.github.io/HoleInOneExtensionCourse-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; tape, two sides",
            es="HAL Laboratory &middot; MSX &middot; cinta de dos caras",
        ),
        claim=dict(
            en="A tape for the golf cartridge: an editor for drawing your own courses, and three made with it. How it works, the 54 "
               "holes drawn from the tape and a new one, drawn with its keys and played on the cartridge. Plus <b>HAL spelled out in "
               "trees, a skull and a bug that resets the MSX</b>.",
            es="Una cinta para el cartucho de golf: un editor para dibujar tus propios campos y tres hechos con &eacute;l. C&oacute;mo "
               "se maneja, los 54 hoyos dibujados desde la cinta y uno nuevo, dibujado con sus teclas y jugado en el cartucho. Y "
               "<b>HAL escrito con &aacute;rboles, una calavera y un fallo que reinicia el MSX</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(29855, i)} bytes in seven files &middot; <b>0</b> unexplained "
                          f"&middot; both sides come back <b>byte for byte</b> &middot; "
                          f"{cif(8655, i)} of code and {cif(21200, i)} of data "
                          f"&middot; {cif(596, i)} routines &middot; the editor commented "
                          f"to <b>51.0%</b>"),
            es=lambda i: (f"{cif(29855, i)} bytes en siete ficheros &middot; <b>0</b> sin explicar "
                          f"&middot; las dos caras salen <b>byte a byte</b> &middot; "
                          f"{cif(8655, i)} de c&oacute;digo y {cif(21200, i)} de datos "
                          f"&middot; {cif(596, i)} rutinas &middot; el editor, comentado "
                          f"al <b>51,0 %</b>"),
        ),
        nota=dict(
            en="The holes drawn from the tape match, pixel by pixel, the ones the editor paints in our own emulator, and the bugs were "
               "caused on purpose. The disk part has only been read.",
            es="Los hoyos dibujados desde la cinta coinciden punto por punto con los que pinta el editor en nuestro propio emulador, y "
               "los fallos est&aacute;n provocados a prop&oacute;sito. La parte del disco solo est&aacute; le&iacute;da.",
        ),
    ),
    dict(
        clave="eggerlandmystery",
        grupo="hal",
        titulo="Eggerland Mystery",
        anio=1985,
        repo="https://github.com/antxiko/EggerlandMystery-disassembly",
        web="https://antxiko.github.io/EggerlandMystery-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 32 KB cartridge",
            es="HAL Laboratory &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en="HAL&rsquo;s puzzle game: push blocks, pick up every heart, turn enemies into eggs and reach the "
               "chest. All <b>105 rounds and 10 BONUS rooms</b> drawn 1:1 by the cartridge itself, the 20 passwords "
               "and the <b>special word</b> that opens rounds 101-105, the CONSTRUCTION editor (tape and disk), "
               "the characters put together in their colours with the routine that draws each one, and the six "
               "tunes. And the secrets: the demo that replays <b>your last game</b>, music that doubles its speed "
               "when the last heart goes, STOP to give up and CTRL to end the game at once.",
            es="El rompecabezas de HAL: empujar bloques, coger todos los corazones, convertir a los enemigos en "
               "huevos y llegar al cofre. Las <b>105 rondas y las 10 salas BONUS</b> dibujadas 1:1 por el propio "
               "cartucho, las 20 claves y la <b>palabra especial</b> que abre las rondas 101-105, el editor "
               "CONSTRUCTION (cinta y disco), los personajes montados con sus colores y la rutina que pinta cada "
               "uno, y las seis m&uacute;sicas. Y los secretos: la demostraci&oacute;n que repite <b>tu &uacute;ltima "
               "partida</b>, la m&uacute;sica que dobla su velocidad al coger el &uacute;ltimo coraz&oacute;n, STOP "
               "para rendirse y CTRL para acabar la partida en el acto.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained &middot; rebuilds the ROM "
                          f"<b>byte for byte</b> &middot; {cif(17215, i)} of code, {cif(15553, i)} of data "
                          f"&middot; {cif(1087, i)} routines &middot; commented to <b>40.5%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar &middot; rehace la ROM "
                          f"<b>byte a byte</b> &middot; {cif(17215, i)} de c&oacute;digo, {cif(15553, i)} de datos "
                          f"&middot; {cif(1087, i)} rutinas &middot; comentado al <b>40,5 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator: its nine screens are openMSX&rsquo;s VRAM, the demo matches "
               "it turn for turn and the six tunes give the same PSG registers in every frame.",
            es="El cartucho ejecutado por nuestro propio emulador: sus nueve pantallas son la VRAM de openMSX, la "
               "demostraci&oacute;n coincide vuelta a vuelta y las seis m&uacute;sicas dan los mismos registros "
               "del PSG en cada cuadro.",
        ),
    ),
    dict(
        clave="eggerland2",
        grupo="hal",
        titulo="Eggerland 2",
        anio=1986,
        repo="https://github.com/antxiko/Eggerland2-disassembly",
        web="https://antxiko.github.io/Eggerland2-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX &middot; 128 KB MegaROM",
            es="HAL Laboratory &middot; MSX &middot; MegaROM de 128 KB",
        ),
        claim=dict(
            en="<i>Meikyuu Shinwa</i>: a maze of <b>100 rooms</b> in ten columns of ten, joined by their doors, and a "
               "special zone of 22 more. Every room drawn 1:1 from the ROM and the <b>whole maze</b> put together, the "
               "puzzle rooms with their conditions and prizes, the powers, the five keys against the clock, the "
               "ten-letter password, the characters read from the code, the eleven tunes and the sampled voices. "
               "And what the code hides: typing <b>HAL and a room number</b> on the password screen, two voices that "
               "never sound, a password that hangs and zones that come back shifted.",
            es="<i>Meikyuu Shinwa</i>: un laberinto de <b>100 salas</b> en diez columnas de diez, unidas por sus "
               "puertas, y una zona especial de 22 m&aacute;s. Cada sala dibujada 1:1 desde la ROM y el "
               "<b>laberinto entero</b> montado, las salas con acertijo con sus condiciones y premios, los poderes, "
               "las cinco llaves contrarreloj, la clave de diez letras, los personajes le&iacute;dos del c&oacute;digo, "
               "las once m&uacute;sicas y las voces digitalizadas. Y lo que esconde el c&oacute;digo: teclear <b>HAL "
               "y un n&uacute;mero de sala</b> en la pantalla de la clave, dos voces que no suenan nunca, una clave que "
               "cuelga y zonas que vuelven corridas.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained &middot; rebuilds the ROM "
                          f"<b>byte for byte</b> &middot; {cif(26308, i)} of code, {cif(104764, i)} of data "
                          f"&middot; {cif(1466, i)} routines &middot; commented to <b>40.1%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar &middot; rehace la ROM "
                          f"<b>byte a byte</b> &middot; {cif(26308, i)} de c&oacute;digo, {cif(104764, i)} de datos "
                          f"&middot; {cif(1466, i)} rutinas &middot; comentado al <b>40,1 %</b>"),
        ),
        nota=dict(
            en="Everything drawn from the ROM by our own code: the 122 rooms and the screens are the same as the "
               "cartridge&rsquo;s and openMSX&rsquo;s, the demo is played by the game&rsquo;s routines turned into "
               "Python (289,070 events the same as the cartridge), the passwords were typed into openMSX and the "
               "eleven tunes give the same PSG registers in every frame.",
            es="Todo dibujado desde la ROM por nuestro propio c&oacute;digo: las 122 salas y las pantallas son las del "
               "cartucho y las de openMSX, la demostraci&oacute;n la juegan las rutinas del juego pasadas a Python "
               "(289.070 sucesos iguales al cartucho), las claves se han tecleado en openMSX y las once m&uacute;sicas "
               "dan los mismos registros del PSG en cada cuadro.",
        ),
    ),
    dict(
        clave="ninjakun",
        grupo="hal",
        titulo="Ninja Kun - Ashura no Sho",
        anio=1987,
        repo="https://github.com/antxiko/NinjaKun-disassembly",
        web="https://antxiko.github.io/NinjaKun-disassembly/",
        meta=dict(
            en="HAL Laboratory (UPL) &middot; MSX2 &middot; 128 KB MegaROM (ASCII 8 KB)",
            es="HAL Laboratory (UPL) &middot; MSX2 &middot; MegaROM de 128 KB (ASCII de 8 KB)",
        ),
        claim=dict(
            en="A red ninja crosses <b>thirty scenes</b> jumping and throwing stars, with the sword skeleton waiting "
               "in scene 21. A game <b>written in C</b> (MSX-C 1.1) with the compiler&rsquo;s library inside three "
               "times. The 30 scenes drawn from the ROM and identical to openMSX, the 19 enemies with their frames, "
               "the skeleton put together piece by piece, the seven songs identical to openMSX and the <b>four "
               "keyboard tricks</b> read during the pause.",
            es="Un ninja rojo cruza <b>treinta escenas</b> saltando y lanzando estrellas, con el esqueleto de la "
               "espada esperando en la 21. Un juego <b>escrito en C</b> (MSX-C 1.1) con la biblioteca del "
               "compilador dentro tres veces. Las 30 escenas dibujadas desde la ROM e iguales a openMSX, los 19 "
               "enemigos con sus cuadros, el esqueleto montado pieza a pieza, las siete canciones id&eacute;nticas "
               "a openMSX y los <b>cuatro trucos del teclado</b> que se leen en la pausa.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained &middot; rebuilds the ROM "
                          f"<b>byte for byte</b> &middot; {cif(34249, i)} of code, {cif(96823, i)} of data "
                          f"&middot; {cif(1538, i)} routines &middot; commented to <b>42.6%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar &middot; rehace la ROM "
                          f"<b>byte a byte</b> &middot; {cif(34249, i)} de c&oacute;digo, {cif(96823, i)} de datos "
                          f"&middot; {cif(1538, i)} rutinas &middot; comentado al <b>42,6 %</b>"),
        ),
        nota=dict(
            en="Everything drawn and played from the ROM by our own code: the 30 scenes and the title give 0 "
               "different bytes against openMSX, its 408 visible sprites all come from the ROM, and the seven songs "
               "give the same PSG registers in every frame.",
            es="Todo dibujado y tocado desde la ROM por nuestro propio c&oacute;digo: las 30 escenas y el t&iacute;tulo "
               "dan 0 bytes distintos con openMSX, sus 408 sprites visibles salen todos de la ROM y las siete "
               "canciones dan los mismos registros del PSG en cada cuadro.",
        ),
    ),
    dict(
        clave="zukkoke",
        grupo="hal",
        titulo="Zukkoke Yajikita Onmitsudoutyuu",
        anio=1987,
        repo="https://github.com/antxiko/Zukkoke-disassembly",
        web="https://antxiko.github.io/Zukkoke-disassembly/",
        meta=dict(
            en="HAL Laboratory &middot; MSX2 &middot; 128 KB MegaROM (ASCII 8 KB)",
            es="HAL Laboratory &middot; MSX2 &middot; MegaROM de 128 KB (ASCII de 8 KB)",
        ),
        claim=dict(
            en="Yaji and Kita on a secret mission through a town of <b>120 screens</b> that is a maze: errands, "
               "shops, an omikuji, a jizo, dogs and guards that drag you to the road, and five secret documents to "
               "gather. The whole town drawn from the ROM, the sprites with their colours, the 267 texts, the ten "
               "songs and the road&rsquo;s tunes identical to openMSX, and <b>four game-over endings</b> the game "
               "has written and never shows.",
            es="Yaji y Kita, de misi&oacute;n secreta por una ciudad de <b>120 pantallas</b> que es un laberinto: "
               "recados, tiendas, una omikuji, un jizo, perros y guardias que te llevan al camino, y cinco "
               "documentos secretos que juntar. La ciudad entera dibujada desde la ROM, los sprites con sus "
               "colores, los 267 textos, las diez m&uacute;sicas y las del camino id&eacute;nticas a openMSX, y "
               "<b>cuatro finales de partida</b> que el juego tiene escritos y nunca ense&ntilde;a.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained &middot; rebuilds the ROM "
                          f"<b>byte for byte</b> &middot; {cif(12519, i)} of code, {cif(118553, i)} of data "
                          f"&middot; {cif(719, i)} routines &middot; commented to <b>54.1%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar &middot; rehace la ROM "
                          f"<b>byte a byte</b> &middot; {cif(12519, i)} de c&oacute;digo, {cif(118553, i)} de datos "
                          f"&middot; {cif(719, i)} rutinas &middot; comentado al <b>54,1 %</b>"),
        ),
        nota=dict(
            en="Everything drawn and played from the ROM by our own code: the 164 screens of the map give 0 "
               "different dots against the cartridge running, the title and the first screen also against "
               "openMSX&rsquo;s VRAM, and the ten songs and three road tunes give the same PSG registers in every "
               "frame.",
            es="Todo dibujado y tocado desde la ROM por nuestro propio c&oacute;digo: las 164 pantallas del mapa dan "
               "0 puntos distintos con el cartucho ejecutado, el t&iacute;tulo y la primera pantalla tambi&eacute;n "
               "con la VRAM de openMSX, y las diez m&uacute;sicas y los tres fondos del camino dan los mismos "
               "registros del PSG en cada cuadro.",
        ),
    ),
    dict(
        clave="vaxol",
        grupo="msx-exclusive",
        titulo="Vaxol",
        anio=1987,
        repo="https://github.com/antxiko/Vaxol-disassembly",
        web="https://antxiko.github.io/Vaxol-disassembly/",
        meta=dict(
            en="Heart Soft &middot; MSX &middot; 128 KB MegaROM (16 KB ASCII mapper)",
            es="Heart Soft &middot; MSX &middot; MegaROM de 128 KB (mapper ASCII de 16 KB)",
        ),
        claim=dict(
            en="A robot, the VAXOL-STOMER, against ZOLGA through five stages. <b>How it is drawn</b> in SCREEN 2: every "
               "object pre-drawn as pattern maps in <b>8 sizes</b>, a real division for the projection, the ground "
               "moved by colour alone. The five stages "
               "played in our own emulator, its 8 songs identical to openMSX, the stage texts with their letter table, a "
               "full energy cheat (<b>right left right left right right right left</b> in the demo, then "
               "<b>Y + A + S</b>), the continue keys and the programmer&rsquo;s signature hidden in the header.",
            es="Un robot, el VAXOL-STOMER, contra ZOLGA en cinco fases. <b>C&oacute;mo se dibuja</b> en SCREEN 2: cada "
               "objeto pregrabado como mapas de patrones en <b>8 tama&ntilde;os</b>, una divisi&oacute;n de verdad "
               "para la proyecci&oacute;n, el suelo movido solo con el color. Las cinco fases jugadas "
               "en un emulador propio, sus 8 canciones id&eacute;nticas a openMSX, los textos de fase con su tabla de letras, un "
               "truco de energ&iacute;a llena (<b>derecha izquierda derecha izquierda derecha derecha derecha "
               "izquierda</b> en la demostraci&oacute;n, y luego <b>Y + A + S</b>), las teclas de continuar y la "
               "firma del programador escondida en la cabecera.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained &middot; rebuilds the ROM "
                          f"<b>byte for byte</b> &middot; {cif(40989, i)} of code, {cif(90083, i)} of data "
                          f"&middot; {cif(2036, i)} routines and labels &middot; commented to <b>40.1%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar &middot; rehace la ROM "
                          f"<b>byte a byte</b> &middot; {cif(40989, i)} de c&oacute;digo, {cif(90083, i)} de datos "
                          f"&middot; {cif(2036, i)} rutinas y etiquetas &middot; comentado al <b>40,1 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator, with the ASCII16 mapper: the 8 songs give the same PSG "
               "writes as openMSX in every frame, the title is pixel for pixel openMSX&rsquo;s, the name table "
               "matches it byte for byte in the demo, and the energy cheat is checked in openMSX.",
            es="El cartucho ejecutado por nuestro propio emulador, con el mapper ASCII16: las 8 canciones dan las "
               "mismas escrituras al PSG que openMSX en todos los cuadros, el t&iacute;tulo es p&iacute;xel a "
               "p&iacute;xel el de openMSX, la tabla de nombres coincide byte a byte en la demostraci&oacute;n y el "
               "truco de la energ&iacute;a est&aacute; cotejado en openMSX.",
        ),
    ),
    dict(
        clave="trueno",
        grupo="dinamic",
        titulo="El Capit&aacute;n Trueno",
        anio=1989,
        repo="https://github.com/antxiko/CapitanTrueno-disassembly",
        web="https://antxiko.github.io/CapitanTrueno-disassembly/",
        meta=dict(
            en="Dinamic / Gamesoft &middot; MSX &middot; two-sided cassette tape",
            es="Dinamic / Gamesoft &middot; MSX &middot; cinta de cassette de dos caras",
        ),
        claim=dict(
            en="The comic-book knight, with Crisp&iacute;n and Goliath, in two parts: a 57-screen castle and a road "
               "that scrolls sideways. Both sides of the tape taken apart and rebuilt byte for byte; both maps drawn "
               "whole from their data, every sprite with who uses it, games as GIFs and the password that opens the "
               "second part: <b>625138</b>.",
            es="El caballero del tebeo, con Crisp&iacute;n y Goliath, en dos partes: un castillo de 57 pantallas y un "
               "camino que se recorre de lado. Las dos caras de la cinta desmontadas y rehechas byte a byte; los dos "
               "mapas enteros dibujados desde sus datos, todos los dibujos con qui&eacute;n los usa, partidas en GIF "
               "y la clave que abre la segunda parte: <b>625138</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(91822, i)} bytes in 10 listings &middot; <b>0</b> unexplained "
                          f"&middot; rebuilds both tapes <b>byte for byte</b> &middot; "
                          f"{cif(26476, i)} of code, {cif(65346, i)} of data "
                          f"&middot; {cif(1994, i)} routines and labels &middot; commented "
                          f"to <b>42.6%</b>"),
            es=lambda i: (f"{cif(91822, i)} bytes en 10 listados &middot; <b>0</b> sin explicar "
                          f"&middot; rehace las dos cintas <b>byte a byte</b> &middot; "
                          f"{cif(26476, i)} de c&oacute;digo, {cif(65346, i)} de datos "
                          f"&middot; {cif(1994, i)} rutinas y etiquetas &middot; comentado "
                          f"al <b>42,6 %</b>"),
        ),
        nota=dict(
            en="The tape run by our own emulator with the machine&rsquo;s real BIOS; the whole VRAM is byte for byte "
               "openMSX&rsquo;s in the menu, standing and walking with the scenery scrolling, the 57 screens of part 1 "
               "and the loading screen match what the game&rsquo;s own code paints, and the four stretches of part 2 "
               "are assembled with the game&rsquo;s own column routine.",
            es="La cinta ejecutada por nuestro propio emulador con la BIOS de verdad de la m&aacute;quina; la VRAM "
               "entera es byte a byte la de openMSX en el men&uacute;, quieto y andando con el decorado en marcha, las "
               "57 pantallas de la parte 1 y la pantalla de carga coinciden con lo que pinta el propio c&oacute;digo "
               "del juego, y los cuatro tramos de la parte 2 se montan con la rutina de columnas del propio juego.",
        ),
    ),
    dict(
        clave="babylon",
        grupo="toho",
        titulo="Lupin III - Babylon no Ougon Densetsu",
        anio=1988,
        repo="https://github.com/antxiko/LupinBabylon-disassembly",
        web="https://antxiko.github.io/LupinBabylon-disassembly/",
        meta=dict(
            en="Toho &middot; MSX2 &middot; 128 KB MegaROM (ASCII 8 KB)",
            es="Toho &middot; MSX2 &middot; MegaROM de 128 KB (ASCII de 8 KB)",
        ),
        claim=dict(
            en="A woman from Babylon who came with Halley&rsquo;s comet asks Lupin for the seven Rosetta stones: "
               "seven stages through the city, the desert, the caves and the ruins of Babylon. The stages drawn room "
               "by room from the ROM, the enemies played in GIF with our own emulator, the 14 songs identical to "
               "openMSX frame by frame, every text translated, every graphic in the ROM, and the secrets: the "
               "<b>SETDMODE</b> pause code for endless lives, the stage you pick on the keyboard when continuing, "
               "the roulette and the two bonus games.",
            es="Una mujer venida de Babilonia con el cometa Halley le pide a Lupin las siete Rosetas: siete fases por "
               "la ciudad, el desierto, las cuevas y las ruinas de Babilonia. Las fases dibujadas habitaci&oacute;n a "
               "habitaci&oacute;n desde la ROM, los enemigos jugados en GIF con nuestro emulador, las 14 "
               "m&uacute;sicas id&eacute;nticas a openMSX cuadro a cuadro, todos los textos traducidos, todos los "
               "gr&aacute;ficos de la ROM y los secretos: la clave <b>SETDMODE</b> de la pausa (vidas sin fin), la "
               "fase que se elige con el teclado al continuar, la ruleta y los dos juegos de premio.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(15176, i)} of code, {cif(115896, i)} of data "
                          f"&middot; {cif(732, i)} routines &middot; commented "
                          f"to <b>55.1%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(15176, i)} de c&oacute;digo, {cif(115896, i)} de datos "
                          f"&middot; {cif(732, i)} rutinas &middot; comentado "
                          f"al <b>55,1 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; its first room and Lupin are byte for byte the game&rsquo;s "
               "VRAM, the pause code is checked in the running game and its 14 songs match openMSX.",
            es="El cartucho ejecutado por nuestro propio emulador; su primera habitaci&oacute;n y Lupin son byte a "
               "byte la VRAM del juego, la clave de la pausa est&aacute; comprobada en el juego ejecutado y sus 14 "
               "m&uacute;sicas coinciden con openMSX.",
        ),
    ),
    dict(
        clave="golvellius",
        grupo="compile",
        titulo="Golvellius",
        anio=1987,
        repo="https://github.com/antxiko/Golvellius-disassembly",
        web="https://antxiko.github.io/Golvellius-disassembly/",
        meta=dict(
            en="Compile &middot; MSX &middot; 128 KB MegaROM (ASCII 16 KB)",
            es="Compile &middot; MSX &middot; MegaROM de 128 KB (ASCII de 16 KB)",
        ),
        claim=dict(
            en="Kelesis crosses a world of <b>144 screens</b> and <b>11 caves</b>, eight of them with a boss, up to "
               "GOLVELLIUS. The world and the caves painted from the ROM and identical to what the game "
               "builds, the enemies and the bosses played in GIF, 35 tunes from its own engine, and the secrets "
               "taken from the code: <b>ten words on the title</b> that change Kelesis&rsquo;s face, a "
               "<b>sound test</b> hidden on the first screen and the conditions of the 73 hidden entrances.",
            es="Kelesis recorre un mundo de <b>144 pantallas</b> y <b>11 cuevas</b>, ocho de ellas con jefe, "
               "hasta GOLVELLIUS. El mundo y las cuevas pintados desde la ROM e id&eacute;nticos a lo que "
               "monta el juego, los enemigos y los jefes jugados en GIF, 35 m&uacute;sicas de su propio motor y "
               "los secretos sacados del c&oacute;digo: <b>diez palabras en el t&iacute;tulo</b> que cambian la "
               "cara de Kelesis, una <b>prueba de sonido</b> escondida en la primera pantalla y las condiciones "
               "de las 73 entradas escondidas.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(29501, i)} of code, {cif(101571, i)} of data "
                          f"&middot; {cif(1848, i)} routines &middot; commented "
                          f"to <b>45.4%</b>"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(29501, i)} de c&oacute;digo, {cif(101571, i)} de datos "
                          f"&middot; {cif(1848, i)} rutinas &middot; comentado "
                          f"al <b>45,4 %</b>"),
        ),
        nota=dict(
            en="The cartridge run by our own emulator; the 35 tunes give the same PSG writes as openMSX on "
               "every frame.",
            es="El cartucho ejecutado por nuestro propio emulador; las 35 m&uacute;sicas dan las mismas "
               "escrituras al PSG que openMSX en todos los cuadros.",
        ),
    ),
    dict(
        clave="puyopuyo",
        grupo="compile",
        titulo="Puyo Puyo",
        anio=1991,
        repo="https://github.com/antxiko/PuyoPuyo-disassembly",
        web="https://antxiko.github.io/PuyoPuyo-disassembly/",
        meta=dict(
            en="Compile &middot; MSX2 &middot; one 720 KB disk",
            es="Compile &middot; MSX2 &middot; un disquete de 720 KB",
        ),
        claim=dict(
            en="Pairs of puyos fall, four of a colour together pop, and the ones above fall into "
               "<b>chains</b>. The whole game <b>transcribed and drawn by our own code</b> from the disk: "
               "ENDLESS with its five levels, Carbuncle and the big puyo, the <b>52 missions</b> played "
               "one by one, two players with the garbage they send each other, and the ending. Every tune "
               "in its <b>three versions</b> (PSG, MSX-MUSIC, MSX-AUDIO), and the secrets from the code: "
               "<b>I or T</b> at the start changes the pieces, ESC shows the credits, HOME forces the PSG, "
               "and the file list of Compile&rsquo;s development disk, where the game was called DOMINOS.",
            es="Caen parejas de puyos, cuatro del mismo color juntos revientan y los de encima caen en "
               "<b>cadena</b>. El juego entero <b>transcrito y dibujado con c&oacute;digo nuestro</b> desde "
               "el disco: el ENDLESS con sus cinco niveles, Carbuncle y el puyo grande, las <b>52 "
               "misiones</b> jugadas una a una, dos jugadores con la basura que se mandan, y el final. Cada "
               "m&uacute;sica en sus <b>tres versiones</b> (PSG, MSX-MUSIC, MSX-AUDIO) y los secretos del "
               "c&oacute;digo: <b>la I o la T</b> al empezar cambian las piezas, ESC ense&ntilde;a los "
               "cr&eacute;ditos, HOME obliga al PSG, y la lista de ficheros del disco de desarrollo de "
               "Compile, donde el juego se llamaba DOMINOS.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(1440, i)} sectors &middot; rebuilds the disk "
                          f"<b>byte for byte</b> &middot; 28 modules, {cif(25611, i)} of code &middot; "
                          f"{cif(1481, i)} routines &middot; commented to <b>53.3%</b>"),
            es=lambda i: (f"{cif(1440, i)} sectores &middot; rehace el disco "
                          f"<b>byte a byte</b> &middot; 28 m&oacute;dulos, {cif(25611, i)} de "
                          f"c&oacute;digo &middot; {cif(1481, i)} rutinas &middot; comentado al "
                          f"<b>53,3 %</b>"),
        ),
        nota=dict(
            en="The game transcribed into Python from the listing and checked frame by frame against "
               "the disk run by our own Z80 and V9938; the music from the disk&rsquo;s own sound engine.",
            es="El juego transcrito a Python desde el listado y cotejado cuadro a cuadro con el disco "
               "ejecutado por nuestro propio Z80 y V9938; la m&uacute;sica, del motor de sonido del "
               "propio disco.",
        ),
    ),
    dict(
        clave="gorbyspipeline",
        grupo="compile",
        titulo="Gorby no Pipeline Daisakusen",
        anio=1991,
        repo="https://github.com/antxiko/GorbysPipeline-disassembly",
        web="https://antxiko.github.io/GorbysPipeline-disassembly/",
        meta=dict(
            en="Compile / Tokuma Shoten &middot; MSX2 &middot; one 720 KB disk",
            es="Compile / Tokuma Shoten &middot; MSX2 &middot; un disquete de 720 KB",
        ),
        claim=dict(
            en="Pairs of pipe pieces fall into a well and the water has to find its way across, to take "
               "the pipeline <b>from Japan to Moscow</b>. Every picture <b>drawn by our own code</b> from "
               "the disk and every stage <b>played by our bot</b> in our own emulator, with the visitors "
               "that come at each score. The <b>14 tunes</b> in PSG, MSX-MUSIC and MSX-AUDIO, checked "
               "frame by frame against the game, and the bugs measured: the water tip that vanishes going "
               "down, the levels past 9 that read code as data, the Z that cannot be typed, and the file "
               "list of Compile&rsquo;s development disk, dated <b>February and March 1991</b>.",
            es="Caen parejas de tuber&iacute;as a un pozo y el agua tiene que encontrar camino para "
               "llevar el oleoducto <b>de Jap&oacute;n a Mosc&uacute;</b>. Cada imagen <b>dibujada con "
               "c&oacute;digo nuestro</b> desde el disco y cada fase <b>jugada por nuestro bot</b> en "
               "nuestro propio emulador, con las visitas que llegan con los puntos. Las <b>14 "
               "m&uacute;sicas</b> en PSG, MSX-MUSIC y MSX-AUDIO, cotejadas cuadro a cuadro con el juego, "
               "y los fallos medidos: la punta del agua que desaparece al bajar, los niveles despu&eacute;s "
               "del 9 que leen c&oacute;digo como datos, la Z que no se puede escribir, y la lista de "
               "ficheros del disco de desarrollo de Compile, con fechas de <b>febrero y marzo de 1991</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(1440, i)} sectors &middot; rebuilds the disk "
                          f"<b>byte for byte</b> &middot; 14 modules, {cif(13683, i)} of code &middot; "
                          f"{cif(763, i)} routines &middot; commented to <b>51.3%</b>"),
            es=lambda i: (f"{cif(1440, i)} sectores &middot; rehace el disco "
                          f"<b>byte a byte</b> &middot; 14 m&oacute;dulos, {cif(13683, i)} de "
                          f"c&oacute;digo &middot; {cif(763, i)} rutinas &middot; comentado al "
                          f"<b>51,3 %</b>"),
        ),
        nota=dict(
            en="Same loader as Puyo Puyo; the music from the disk&rsquo;s own sound engine, the GIFs "
               "from games played in our own Z80 and V9938.",
            es="El mismo cargador que Puyo Puyo; la m&uacute;sica, del motor de sonido del propio disco, "
               "y los GIF, de partidas jugadas en nuestro propio Z80 y V9938.",
        ),
    ),
    dict(
        clave="magicalkidwiz",
        grupo="sony",
        titulo="Magical Kid Wiz",
        anio=1986,
        repo="https://github.com/antxiko/MagicalKidWiz-disassembly",
        web="https://antxiko.github.io/MagicalKidWiz-disassembly/",
        meta=dict(
            en="Sony / Seibu Kaihatsu &middot; MSX &middot; 32 KB cartridge",
            es="Sony / Seibu Kaihatsu &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en="A boy wizard crosses three rounds of scrolling outdoors, ten rooms whose doors lead somewhere "
               "else in each round and a climbing tower, to beat three dragons and lay the bridge to the "
               "princess, who in the first two rounds <b>is not one</b>. The rounds as <b>1:1 maps</b> drawn "
               "from the ROM, every enemy and dragon <b>played by the cartridge</b> in our own emulator, the nine "
               "tunes checked against openMSX, and what the code hides: dragons that are <b>invisible</b> if "
               "beaten out of order, a joystick cheat, a test joystick left inside and a game with no enemies "
               "after the ending.",
            es="Un ni&ntilde;o mago cruza tres rondas de exterior que se desplaza, diez salas cuyas puertas "
               "llevan a otro sitio en cada ronda y una torre que sube, para vencer a tres dragones y tender el "
               "puente hasta la princesa, que en las dos primeras rondas <b>no lo es</b>. Las rondas en "
               "<b>mapas 1:1</b> dibujados desde la ROM, cada enemigo y dragón <b>jugado por el cartucho</b> en "
               "nuestro propio emulador, las nueve m&uacute;sicas cotejadas con openMSX, y lo que esconde el "
               "c&oacute;digo: dragones <b>invisibles</b> si no se vencen en orden, un truco de palanca, una "
               "palanca de pruebas que se qued&oacute; dentro y una partida sin enemigos despu&eacute;s del "
               "final.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; rebuilds the ROM <b>byte for byte</b> &middot; "
                          f"{cif(14650, i)} of code &middot; {cif(812, i)} routines &middot; commented to "
                          f"<b>40.7%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; rehace la ROM <b>byte a byte</b> &middot; "
                          f"{cif(14650, i)} de c&oacute;digo &middot; {cif(812, i)} rutinas &middot; comentado "
                          f"al <b>40,7 %</b>"),
        ),
        nota=dict(
            en="Every picture drawn from the ROM by our own code; the GIFs, games played by the cartridge on "
               "our own Z80; the music from its own sound engine.",
            es="Cada imagen dibujada desde la ROM con c&oacute;digo nuestro; los GIF, partidas jugadas por el "
               "cartucho en nuestro propio Z80; la m&uacute;sica, de su propio motor de sonido.",
        ),
    ),
    dict(
        clave="psychoworld",
        grupo="hertz",
        titulo="Psycho World",
        anio=1988,
        repo="https://github.com/antxiko/PsychoWorld-disassembly",
        web="https://antxiko.github.io/PsychoWorld-disassembly/",
        meta=dict(
            en="Hertz &middot; MSX2 &middot; one 720 KB disk",
            es="Hertz &middot; MSX2 &middot; un disquete de 720 KB",
        ),
        claim=dict(
            en="Lucia, a girl with ESP powers, crosses nine worlds to rescue her twin sister Cecil, on a disk "
               "whose COMMAND.COM is <b>not the command interpreter but the game</b>. The story scenes and the "
               "maps of every world <b>drawn by our own code</b> from the disk, with their enemies; bosses and "
               "scenes <b>played by the game</b> in our own emulator; the <b>19 tunes</b> in MSX-MUSIC and PSG "
               "from its own sound engines; and what the code hides: a protection that <b>demands a disk "
               "error</b>, a development mode left inside, a power that quotes Dragon Quest and a part written "
               "in C.",
            es="Lucia, una chica con poderes ESP, cruza nueve mundos para rescatar a su gemela Cecil, en un "
               "disco cuyo COMMAND.COM <b>no es el int&eacute;rprete de &oacute;rdenes sino el juego</b>. Las "
               "escenas de la historia y los mapas de cada mundo <b>dibujados con c&oacute;digo nuestro</b> "
               "desde el disco, con sus enemigos; jefes y escenas <b>jugados por el juego</b> en nuestro propio "
               "emulador; las <b>19 m&uacute;sicas</b> en MSX-MUSIC y PSG, de sus propios motores de sonido; y "
               "lo que esconde el c&oacute;digo: una protecci&oacute;n que <b>exige un error de disco</b>, un "
               "modo de desarrollo que se qued&oacute; dentro, un poder que cita a Dragon Quest y una parte "
               "escrita en C.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(1440, i)} sectors &middot; rebuilds the disk "
                          f"<b>byte for byte</b> &middot; 76 modules, {cif(95058, i)} of code &middot; "
                          f"{cif(5408, i)} routines &middot; commented to <b>79.7%</b>"),
            es=lambda i: (f"{cif(1440, i)} sectores &middot; rehace el disco "
                          f"<b>byte a byte</b> &middot; 76 m&oacute;dulos, {cif(95058, i)} de "
                          f"c&oacute;digo &middot; {cif(5408, i)} rutinas &middot; comentado al "
                          f"<b>79,7 %</b>"),
        ),
        nota=dict(
            en="Every picture unpacked from the disk by our own code; the GIFs, games running in our own Z80 "
               "and V9938; the music from the disk&rsquo;s own sound engines.",
            es="Cada imagen desempaquetada del disco con c&oacute;digo nuestro; los GIF, partidas en nuestro "
               "propio Z80 y V9938; la m&uacute;sica, de los motores de sonido del propio disco.",
        ),
    ),
    dict(
        clave="rambo",
        grupo="packinvideo",
        titulo="Rambo",
        anio=1985,
        repo="https://github.com/antxiko/Rambo-disassembly",
        web="https://antxiko.github.io/Rambo-disassembly/",
        meta=dict(
            en="Pack-In-Video &middot; MSX &middot; 32 KB cartridge",
            es="Pack-In-Video &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en="Rambo crosses a single map of 68 by 100 cells with 63 enemies, frees the prisoner, finds the GAS "
               "and escapes by helicopter. The whole map at <b>1:1</b> drawn from the ROM, with every enemy and "
               "special point; the demo and the three endings <b>played by the cartridge</b> in our own Z80 and "
               "matching openMSX turn by turn; four tunes checked against its PSG; and what the code hides: a "
               "test mode, a <b>third launcher it forgets to check</b>, a protection that turns every game into "
               "the demo if the cartridge is copied to RAM, and a message for RYUU-chan.",
            es="Rambo cruza un solo mapa de 68 por 100 casillas con 63 enemigos, libera al prisionero, busca el "
               "GAS y escapa en helic&oacute;ptero. El mapa entero a <b>1:1</b> dibujado desde la ROM, con cada "
               "enemigo y cada punto especial; la demostraci&oacute;n y los tres finales <b>jugados por el "
               "cartucho</b> en nuestro propio Z80 e iguales a openMSX vuelta a vuelta; cuatro m&uacute;sicas "
               "cotejadas con su PSG; y lo que esconde el c&oacute;digo: un modo de pruebas, una <b>tercera "
               "lanzadera que no mira</b>, una protecci&oacute;n que convierte toda partida en la "
               "demostraci&oacute;n si el cartucho se copia a RAM, y un mensaje para RYUU-chan.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; rebuilds the ROM <b>byte for byte</b> &middot; "
                          f"{cif(12411, i)} of code &middot; {cif(742, i)} routines &middot; commented to "
                          f"<b>40.2%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; rehace la ROM <b>byte a byte</b> &middot; "
                          f"{cif(12411, i)} de c&oacute;digo &middot; {cif(742, i)} rutinas &middot; comentado "
                          f"al <b>40,2 %</b>"),
        ),
        nota=dict(
            en="Every picture drawn from the ROM by our own code; the GIFs, played by the cartridge on our own "
               "Z80; the music from its own sound engine.",
            es="Cada imagen dibujada desde la ROM con c&oacute;digo nuestro; los GIF, jugados por el cartucho en "
               "nuestro propio Z80; la m&uacute;sica, de su propio motor de sonido.",
        ),
    ),
    dict(
        clave="elevatoraction",
        grupo="ports",
        titulo="Elevator Action",
        anio=1985,
        repo="https://github.com/antxiko/ElevatorAction-disassembly",
        web="https://antxiko.github.io/ElevatorAction-disassembly/",
        meta=dict(
            en="Taito &middot; MSX &middot; 32 KB cartridge",
            es="Taito &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en="A spy works his way down thirty floors by lift and escalator to the car in the basement. "
               "<b>The red doors and the lift that reaches the car are drawn by lot each round</b>, and the "
               "cartridge carries <b>a copy of the memory of the MSX it was burnt with</b>, function keys "
               "included.",
            es="Un espía baja treinta plantas en ascensor y escalera mecánica hasta el coche del sótano. "
               "<b>Las puertas rojas y el ascensor que llega al coche se sortean en cada ronda</b>, y el "
               "cartucho lleva dentro <b>una copia de la memoria del MSX con el que se grabó</b>, teclas de "
               "función incluidas.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(13361, i)} of code, {cif(19407, i)} of data "
                          f"&middot; {cif(857, i)} routines &middot; commented "
                          f"to <b>49.9%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(13361, i)} de código, {cif(19407, i)} de datos "
                          f"&middot; {cif(857, i)} rutinas &middot; comentado "
                          f"al <b>49,9 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="elevatoraction-sg",
        grupo="ports",
        titulo="Elevator Action (SG-1000)",
        anio=1985,
        repo="https://github.com/antxiko/ElevatorAction-SG1000-disassembly",
        web="https://antxiko.github.io/ElevatorAction-SG1000-disassembly/",
        meta=dict(
            en="Sega &middot; SG-1000 &middot; 32 KB cartridge",
            es="Sega &middot; SG-1000 &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en="The same spy and the same tower as on the MSX, but <b>Sega wrote it from scratch</b>: of 8,174 "
               "six-instruction sequences, only one matches. Fifteen fixed buildings, enemies that think with lists "
               "of rules and press a virtual joypad, and a clock that lets every agent loose after four minutes.",
            es="El mismo espía y el mismo rascacielos que en MSX, pero <b>Sega lo escribió de cero</b>: de 8.174 "
               "secuencias de seis instrucciones, solo una coincide. Quince edificios fijos, enemigos que piensan con "
               "listas de reglas y pulsan un mando virtual, y un reloj que a los cuatro minutos suelta a todos.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(17431, i)} of code, {cif(15337, i)} of data "
                          f"&middot; {cif(952, i)} routines &middot; commented "
                          f"to <b>46.2%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(17431, i)} de código, {cif(15337, i)} de datos "
                          f"&middot; {cif(952, i)} rutinas &middot; comentado "
                          f"al <b>46,2 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="alcazar",
        grupo="ports",
        titulo="Alcazar - The Forgotten Fortress",
        anio=1985,
        repo="https://github.com/antxiko/Alcazar-disassembly",
        web="https://antxiko.github.io/Alcazar-disassembly/",
        meta=dict(
            en="Activision / Pony Canyon &middot; MSX &middot; 16 KB cartridge",
            es="Activision / Pony Canyon &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="An explorer crosses a kingdom of castles to sit on the Alcazar's throne. The game <b>never calls the "
               "BIOS</b>, keeps the VDP registers in its own header and plays sound effects written for the "
               "<b>SN76489</b>, translating them to the MSX's AY as they sound. Seven demons, eleven objects and four "
               "kingdoms, all of it run from the ROM and checked against openMSX.",
            es="Un explorador cruza un reino de castillos para sentarse en el trono del Alcázar. El juego <b>no llama "
               "nunca a la BIOS</b>, guarda los registros del VDP en su propia cabecera y toca efectos escritos para el "
               "<b>SN76489</b>, que traduce al AY del MSX mientras suenan. Siete demonios, once objetos y cuatro reinos, "
               "todo ejecutando la ROM y cotejado con openMSX.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(9449, i)} of code, {cif(6935, i)} of data "
                          f"&middot; {cif(542, i)} routines &middot; commented "
                          f"to <b>40.1%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(9449, i)} de código, {cif(6935, i)} de datos "
                          f"&middot; {cif(542, i)} rutinas &middot; comentado "
                          f"al <b>40,1 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="pitfall",
        grupo="ports",
        titulo="Pitfall!",
        anio=1984,
        repo="https://github.com/antxiko/Pitfall-MSX-disassembly",
        web="https://antxiko.github.io/Pitfall-MSX-disassembly/",
        meta=dict(
            en="Activision &middot; MSX &middot; 16 KB cartridge",
            es="Activision &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="There is no map inside: the jungle's 255 screens come out of an "
               "eight-bit shift register, and the 32 treasures are exactly the 32 "
               "scenes of one kind. The vine is drawn frame by frame onto a bitmap "
               "in RAM, so the rope you see is arithmetic, not a graphic.",
            es="Dentro no hay ni un mapa guardado: las 255 pantallas de la selva "
               "salen de un registro de desplazamiento de ocho bits, y los 32 "
               "tesoros son exactamente las 32 escenas de un tipo. La liana se "
               "dibuja fotograma a fotograma en un bitmap en RAM: la cuerda que se "
               "ve es aritmética, no un gráfico.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(9467, i)} of code, {cif(6917, i)} of data "
                          f"&middot; {cif(337, i)} routines &middot; commented to <b>24.5%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(9467, i)} de código, {cif(6917, i)} de datos "
                          f"&middot; {cif(337, i)} rutinas &middot; comentado al <b>24,5 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="pippols",
        grupo="konami",
        titulo="Pippols",
        anio=1985,
        repo="https://github.com/antxiko/Pippols-disassembly",
        web="https://antxiko.github.io/Pippols-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 16 KB cartridge &middot; RC-729",
            es="Konami &middot; MSX &middot; cartucho de 16 KB &middot; RC-729",
        ),
        claim=dict(
            en="It scrolls one pixel at a time in a video mode with no scroll "
               "register: the background sits in video memory eight times over, "
               "each copy a pixel lower, and the whole screen is rewritten every "
               "frame. That costs three quarters of the machine's time, measured "
               "in the emulator, and the road of every stage fits in 328 bytes.",
            es="Se desplaza de pixel en pixel en un modo de vídeo que no tiene "
               "registro de desplazamiento: el fondo está ocho veces en la memoria "
               "de vídeo, cada copia bajada un pixel más, y la pantalla entera se "
               "reescribe cada fotograma. Eso cuesta tres cuartas partes del tiempo "
               "de la máquina, medido en el emulador, y el camino de todas las "
               "fases cabe en 328 bytes.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(9099, i)} of code, {cif(7285, i)} of data "
                          f"&middot; {cif(675, i)} routines &middot; commented to <b>23.1%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(9099, i)} de código, {cif(7285, i)} de datos "
                          f"&middot; {cif(675, i)} rutinas &middot; comentado al <b>23,1 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="demonia",
        grupo="msx-exclusive",
        titulo="Demonia",
        anio=1986,
        repo="https://github.com/antxiko/Demonia-disassembly",
        web="https://antxiko.github.io/Demonia-disassembly/",
        meta=dict(
            en="Microids &middot; MSX &middot; 58,334-byte cassette",
            es="Microids &middot; MSX &middot; cinta de 58.334 bytes",
        ),
        claim=dict(
            en="It does not fit in the RAM an MSX booted into BASIC can see, so "
               "it hides twenty-six kilobytes underneath the BASIC ROM. And "
               "riding inside it, a 1984 machine code monitor by the same "
               "author: its back door still wired to CTRL+STOP, its command "
               "table buried under the game&rsquo;s own screen records, and in "
               "the single-step buffer the last instruction it ever ran before "
               "someone saved the tape.",
            es="No cabe en la RAM que ve un MSX arrancado desde BASIC, así que "
               "esconde veintiséis kilobytes debajo de la ROM del BASIC. Y "
               "dentro viaja, de polizón, un monitor de código máquina de 1984 "
               "del mismo autor: con su puerta trasera todavía enchufada al "
               "CTRL+STOP, sus órdenes tapadas por las fichas de pantalla del "
               "juego, y en el búfer del paso a paso la última instrucción que "
               "ejecutó antes de que alguien grabara la cinta.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(58334, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(20299, i)} of code, {cif(37597, i)} of data "
                          f"&middot; {cif(1308, i)} routines &middot; commented at "
                          f"<b>33.0%</b>, no routine below 10%"),
            es=lambda i: (f"{cif(58334, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(20299, i)} de código, {cif(37597, i)} de datos "
                          f"&middot; {cif(1308, i)} rutinas &middot; comentado "
                          f"al <b>33,0 %</b>, ninguna rutina por debajo del 10 %"),
        ),
        nota=dict(
            en="The 26 screens on its site are not screenshots: they are drawn "
               "from the tape&rsquo;s own bytes.",
            es="Las 26 pantallas de su web no son capturas: están dibujadas "
               "desde los propios bytes de la cinta.",
        ),
    ),
    dict(
        clave="nemesis",
        grupo="konami",
        titulo="Nemesis / Gradius",
        anio=1986,
        repo="https://github.com/antxiko/Nemesis-disassembly",
        web="https://antxiko.github.io/Nemesis-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 128 KB MegaROM &middot; RC-742",
            es="Konami &middot; MSX &middot; MegaROM de 128 KB &middot; RC-742",
        ),
        claim=dict(
            en="Twelve stages of Gradius in a 128 KB MegaROM, and the terrain is "
               "not in video memory: it is <b>22 rows of 32 cells in RAM</b>, "
               "shifted one column left by hand every scroll step with 22 "
               "<code>ldir</code>s. That is what lets the twelve maps on the site "
               "be <b>drawn from the ROM</b> and checked against the cartridge "
               "running. There is no random generator anywhere in the 128 KB: "
               "the stars, the falling rocks and the out-of-step blinking all "
               "come out of <b>the Z80&rsquo;s R register</b>.",
            es="Doce fases de Gradius en un MegaROM de 128 KB, y el terreno no "
               "está en la memoria de vídeo: son <b>22 filas de 32 casillas en la "
               "RAM</b>, que se corren una columna a la izquierda a mano en cada "
               "paso de scroll con 22 <code>ldir</code>. Eso es lo que permite que "
               "los doce mapas de la web estén <b>dibujados desde la ROM</b> y "
               "comprobados contra el cartucho corriendo. En los 128 KB no hay ni "
               "un generador de azar: las estrellas, la lluvia de piedras y el "
               "parpadeo a destiempo salen todos del <b>registro R del Z80</b>.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(25471, i)} of code, {cif(105601, i)} of data "
                          f"&middot; {cif(1540, i)} routines &middot; commented "
                          f"to <b>23.4%</b> &middot; <b>12</b> maps"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(25471, i)} de código, {cif(105601, i)} de datos "
                          f"&middot; {cif(1540, i)} rutinas &middot; comentado "
                          f"al <b>23,4 %</b> &middot; <b>12</b> mapas"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="f1spirit",
        grupo="konami",
        titulo="F-1 Spirit &mdash; The Way to Formula 1",
        anio=1987,
        repo="https://github.com/antxiko/F1Spirit-disassembly",
        web="https://antxiko.github.io/F1Spirit-disassembly/",
        meta=dict(
            en="Konami &middot; MSX &middot; 128 KB MegaROM &middot; RC-752",
            es="Konami &middot; MSX &middot; MegaROM de 128 KB &middot; RC-752",
        ),
        claim=dict(
            en="The first MegaROM in this series, with the Konami SCC mapper and "
               "the SCC sound chip: sixteen 8 KB pages the game swaps in and out, "
               "so there is not one listing but sixteen. The depth of the road is "
               "not perspective: SCREEN 2 keeps three pattern banks, one per third "
               "of the screen, and the cartridge loads <b>different drawings under "
               "the same index</b> at the top and at the bottom. And its 21 "
               "circuits are lists of pieces that can be rewritten &mdash; there is "
               "an editor to do it, and it runs in the browser.",
            es="El primer MegaROM de la serie, con mapper Konami SCC y chip de "
               "sonido SCC: dieciséis páginas de 8 KB que el juego va metiendo y "
               "sacando, así que aquí no hay un listado sino dieciséis. La "
               "profundidad de la carretera no es perspectiva: en SCREEN 2 hay tres "
               "bancos de patrones, uno por tercio de pantalla, y el cartucho carga "
               "<b>dibujos distintos bajo el mismo índice</b> arriba y abajo. Y sus "
               "21 circuitos son listas de piezas que se pueden reescribir: hay un "
               "editor para hacerlo, y funciona en el navegador.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(131072, i)} bytes &middot; <b>100%</b> explained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(31591, i)} of code, {cif(99481, i)} of data "
                          f"&middot; {cif(1953, i)} routines &middot; commented to "
                          f"<b>24.2%</b> &middot; "
                          f"<b>21</b> circuits"),
            es=lambda i: (f"{cif(131072, i)} bytes &middot; <b>100 %</b> explicado "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(31591, i)} de código, {cif(99481, i)} de datos "
                          f"&middot; {cif(1953, i)} rutinas &middot; comentado al "
                          f"<b>24,2 %</b> &middot; "
                          f"<b>21</b> circuitos"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="colt36",
        grupo="msx-exclusive",
        titulo="Colt 36",
        anio=1987,
        repo="https://github.com/antxiko/Colt36-disassembly",
        web="https://antxiko.github.io/Colt36-disassembly/",
        meta=dict(
            en="Topo Soft &middot; MSX &middot; cassette tape",
            es="Topo Soft &middot; MSX &middot; cinta de cassette",
        ),
        claim=dict(
            en="The game turned out to be written in BASIC: a tokenised MSX-BASIC "
               "program 63 lines long, with 45 bytes of Z80 at the end to start the "
               "interpreter, and a scrolling engine seventeen bytes long. Of the "
               "34,239 bytes on the tape there are 1,566 whose contents nobody has "
               "identified, published as a WANTED poster with every measurement "
               "next to it.",
            es="El juego resultó estar escrito en BASIC: un programa MSX-BASIC "
               "tokenizado de 63 líneas, con 45 bytes de Z80 al final para arrancar "
               "el intérprete, y un motor de scroll de diecisiete bytes. De los "
               "34.239 bytes de la cinta hay 1.566 cuyo contenido nadie ha "
               "identificado, publicados como un cartel de SE BUSCA con todas las "
               "medidas al lado.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(34239, i)} bytes &middot; <b>100%</b> accounted "
                          f"for &middot; reassembled and re-tokenised <b>byte for "
                          f"byte</b> &middot; only {cif(997, i)} bytes of machine "
                          f"code, commented to <b>37.7%</b> &middot; {cif(1566, i)} bytes "
                          f"unidentified"),
            es=lambda i: (f"{cif(34239, i)} bytes &middot; <b>100 %</b> explicado "
                          f"&middot; reensamblado y retokenizado <b>byte a byte</b> "
                          f"&middot; solo {cif(997, i)} bytes de código máquina, comentado "
                          f"al <b>37,7 %</b> "
                          f"&middot; {cif(1566, i)} bytes sin identificar"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="trailblazer",
        grupo="ports",
        titulo="Trailblazer",
        anio=1986,
        repo="https://github.com/antxiko/Trailblazer-disassembly",
        web="https://antxiko.github.io/Trailblazer-disassembly/",
        meta=dict(
            en="Gremlin Graphics &middot; MSX &middot; cassette tape",
            es="Gremlin Graphics &middot; MSX &middot; cinta de cassette",
        ),
        claim=dict(
            en="A track in perspective that is <b>drawn nowhere at all</b>: the "
               "routine that paints it <b>rewrites itself</b> on every row with "
               "the pixels it needs, and what is stored are fourteen lists of "
               "indices into a table of rows. Five bands repainted at five "
               "different rates make the depth &mdash; no division, no table, "
               "not one multiply.",
            es="Una pista en perspectiva que <b>no está dibujada en ninguna "
               "parte</b>: la rutina que la pinta <b>se reescribe a sí misma</b> "
               "cada fila con los píxeles que le tocan, y lo que hay guardado "
               "son catorce listas de índices a una tabla de filas. Cinco "
               "bandas repintadas a cinco ritmos distintos hacen la profundidad "
               "&mdash;sin división, sin tabla y sin una sola multiplicación&mdash;.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(38299, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; the tape reassembles <b>byte for byte</b> "
                          f"&middot; {cif(6556, i)} of code, {cif(31743, i)} of "
                          f"data &middot; {cif(355, i)} routines &middot; "
                          f"commented to <b>30.8%</b>"),
            es=lambda i: (f"{cif(38299, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; la cinta reensambla <b>byte a byte</b> "
                          f"&middot; {cif(6556, i)} de código, {cif(31743, i)} de "
                          f"datos &middot; {cif(355, i)} rutinas &middot; "
                          f"comentado al <b>30,8 %</b>"),
        ),
        nota=dict(
            en="The loader does not read the tape: it <b>builds a bridge on the "
               "stack</b> and rewrites it three times.",
            es="El cargador no lee la cinta: <b>monta un puente en la pila</b> y "
               "se lo reescribe tres veces.",
        ),
    ),
    dict(
        clave="stardust",
        grupo="ports",
        titulo="Stardust",
        anio=1987,
        repo="https://github.com/antxiko/Stardust-MSX-disassembly",
        web="https://antxiko.github.io/Stardust-MSX-disassembly/",
        meta=dict(
            en="Topo Soft &middot; MSX &middot; cassette tape",
            es="Topo Soft &middot; MSX &middot; cinta de cassette",
        ),
        claim=dict(
            en="A ZX Spectrum conversion that brought the Spectrum's tape system "
               "across with it, not just the graphics: Spectrum blocks instead of "
               "the MSX's own, a loader that reimplements LD-BYTES with the same "
               "register interface, and RAM mapped into pages 1 and 2 to get the "
               "flat 48K the Spectrum has as standard. And it is multiload: two "
               "different programs on one cassette.",
            es="Una conversión del ZX Spectrum que se trajo el sistema de cinta del "
               "Spectrum, no solo los gráficos: bloques del Spectrum en vez de los "
               "del MSX, un cargador que reimplementa LD-BYTES con el mismo "
               "interfaz de registros, y RAM mapeada en las páginas 1 y 2 para "
               "tener los 48K planos que el Spectrum da de serie. Y es multicarga: "
               "dos programas distintos en un mismo cassette.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(93861, i)} bytes &middot; <b>100%</b> accounted "
                          f"for &middot; <b>five listings</b>, all <b>byte for "
                          f"byte</b> &middot; {cif(1148, i)} routines &middot; commented to "
                          f"<b>31.2%</b>"),
            es=lambda i: (f"{cif(93861, i)} bytes &middot; <b>100 %</b> explicado "
                          f"&middot; <b>cinco listados</b>, todos <b>byte a byte</b> "
                          f"&middot; {cif(1148, i)} rutinas &middot; comentado al "
                          f"<b>31,2 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="temptations",
        grupo="msx-exclusive",
        titulo="Temptations",
        anio=1988,
        repo="https://github.com/antxiko/temptations-disassembly",
        web="https://antxiko.github.io/temptations-disassembly/",
        meta=dict(
            en="Topo Soft &middot; MSX &middot; cassette tape",
            es="Topo Soft &middot; MSX &middot; cinta de cassette",
        ),
        claim=dict(
            en="The punishment for cheating never fires, and not because they meant "
               "it that way: they forgot to initialise the flag that triggers it, "
               "the only variable in the game that is read but never set. And the "
               "only published cheat for the game, from a 1988 book, has a typo "
               "&mdash; B4CC for 84CC &mdash; confirmed in an emulator.",
            es="El castigo por hacer trampas no salta nunca, y no porque lo "
               "quisieran así: se olvidaron de inicializar la bandera que lo "
               "dispara, la única variable del juego que se lee y nunca se escribe. "
               "Y el único truco publicado del juego, de un libro de 1988, tiene "
               "una errata &mdash;B4CC por 84CC&mdash; comprobada en el emulador.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(40449, i)} bytes &middot; <b>100%</b> accounted "
                          f"for &middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(553, i)} routines, {cif(73, i)} data blocks "
                          f"&middot; commented to <b>35.8%</b> "
                          f"&middot; {cif(29, i)} screens drawn from the binary"),
            es=lambda i: (f"{cif(40449, i)} bytes &middot; <b>100 %</b> explicado "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(553, i)} rutinas, {cif(73, i)} bloques de datos "
                          f"&middot; comentado al <b>35,8 %</b> "
                          f"&middot; {cif(29, i)} pantallas dibujadas desde el "
                          f"binario"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="alehop",
        grupo="msx-exclusive",
        titulo="Ale Hop!",
        anio=1988,
        repo="https://github.com/antxiko/AleHop-disassembly",
        web="https://antxiko.github.io/AleHop-disassembly/",
        meta=dict(
            en="Topo Soft &middot; MSX &middot; cassette tape",
            es="Topo Soft &middot; MSX &middot; cinta de cassette",
        ),
        claim=dict(
            en="The game loads on top of the ROM: all 42,645 bytes go into page 0, "
               "where the MSX BIOS lives, and the 35 KB of graphics and maps stay "
               "hidden underneath it, uncovered for an instant each time a level "
               "loads. That one decision is why this disassembly is several "
               "listings and not one. 135 bytes never execute.",
            es="El juego carga encima de la ROM: los 42.645 bytes van a la página "
               "0, donde vive la BIOS del MSX, y los 35 KB de gráficos y mapas se "
               "quedan escondidos debajo, al descubierto solo un instante cada vez "
               "que carga un nivel. Esa decisión es la razón de que este "
               "desensamblado sean varios listados y no uno. 135 bytes no se "
               "ejecutan nunca.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(42645, i)} bytes in the game block &middot; "
                          f"<b>0</b> unexplained &middot; the modules reassemble "
                          f"<b>byte for byte</b> and the rebuilt tape has the "
                          f"<b>same sha256</b> &middot; {cif(4588, i)} of code, "
                          f"{cif(38057, i)} of data &middot; commented to <b>32.7%</b>"),
            es=lambda i: (f"{cif(42645, i)} bytes en el bloque del juego &middot; "
                          f"<b>0</b> sin explicar &middot; los módulos reensamblan "
                          f"<b>byte a byte</b> y la cinta regenerada tiene el "
                          f"<b>mismo sha256</b> &middot; {cif(4588, i)} de código, "
                          f"{cif(38057, i)} de datos &middot; comentado al <b>32,7 %</b>"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="rastan",
        grupo="ports",
        titulo="Rastan Saga",
        anio=1988,
        repo="https://github.com/antxiko/RastanSaga-disassembly",
        web="https://antxiko.github.io/RastanSaga-disassembly/",
        meta=dict(
            en="Taito &middot; MSX2 &middot; 256 KB cartridge",
            es="Taito &middot; MSX2 &middot; cartucho de 256 KB",
        ),
        claim=dict(
            en="The seven rounds, 255 screens built from their maps with their "
               "enemies and bosses, Rastan in his three layers, <b>the dragon "
               "stage the game skips</b> and <b>an ending it never draws</b>, all "
               "drawn from the ROM. In the header, <b>a test cheat</b>: byte "
               "0x4010 set to 1 and key 7 jumps to the next stage.",
            es="Las siete rondas, 255 pantallas montadas desde sus mapas con sus "
               "enemigos y sus jefes, Rastan en sus tres capas, <b>la fase del "
               "dragón que el juego se salta</b> y <b>un final que no pinta</b>, "
               "todo dibujado desde la ROM. En la cabecera, <b>un truco de "
               "pruebas</b>: el byte 0x4010 a 1 y la tecla 7 pasa de fase.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(29820, i)} of code, {cif(232324, i)} of data "
                          f"&middot; {cif(1406, i)} routines &middot; commented "
                          f"to <b>46.1%</b>, none below 10%"),
            es=lambda i: (f"{cif(262144, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(29820, i)} de código, {cif(232324, i)} de datos "
                          f"&middot; {cif(1406, i)} rutinas &middot; comentado al "
                          f"<b>46,1 %</b>, ninguna por debajo del 10 %"),
        ),
        nota=dict(en=None, es=None),
    ),
    dict(
        clave="war",
        grupo="ports",
        titulo="War in Middle Earth",
        anio=1989,
        repo="https://github.com/antxiko/WarinMiddleEarth-MSX-disassembly",
        web="https://antxiko.github.io/WarinMiddleEarth-MSX-disassembly/",
        meta=dict(
            en="Melbourne House / Dro Soft &middot; MSX &middot; 62,261-byte cassette",
            es="Melbourne House / Dro Soft &middot; MSX &middot; cinta de 62.261 bytes",
        ),
        claim=dict(
            en="A ZX Spectrum conversion that brought the whole tape system across "
               "&mdash; Spectrum blocks, a hand-written LD-BYTES &mdash; along with "
               "the colour attribute glued behind every map tile, which is why they "
               "are nine bytes long and not eight. It even brought the beeper sound "
               "engine, and then nothing ever calls it: the four places that ask for "
               "a sound effect all land on a bare <code>ret</code>, and of the MSX&rsquo;s "
               "PSG only the two joystick registers are ever written. The game is "
               "silent.",
            es="Una conversión del ZX Spectrum que se trajo el sistema de cinta "
               "entero &mdash;bloques del Spectrum, un LD-BYTES escrito a mano&mdash; "
               "y el atributo de color pegado detrás de cada tile del mapa, que por "
               "eso ocupan nueve bytes y no ocho. Se trajo hasta el motor de sonido "
               "del altavoz, y luego no lo llama nadie: los cuatro sitios que piden "
               "un efecto acaban en un <code>ret</code> pelado, y del PSG del MSX "
               "solo se escriben los dos registros del joystick. El juego es mudo.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(62261, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; <b>five listings</b>, all <b>byte for byte</b> "
                          f"&middot; {cif(11814, i)} of code, {cif(50191, i)} of data "
                          f"&middot; {cif(766, i)} routines &middot; commented at "
                          f"<b>29.7%</b>, no routine below 10%"),
            es=lambda i: (f"{cif(62261, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; <b>cinco listados</b>, todos <b>byte a byte</b> "
                          f"&middot; {cif(11814, i)} de código, {cif(50191, i)} de datos "
                          f"&middot; {cif(766, i)} rutinas &middot; comentado al "
                          f"<b>29,7 %</b>, ninguna rutina por debajo del 10 %"),
        ),
        nota=dict(
            en="the loading screen on its site is not a screenshot: it is drawn from "
               "the tape, credits and all",
            es="la pantalla de carga de su web no es una captura: está dibujada desde "
               "la cinta, con sus créditos y todo",
        ),
    ),
    dict(
        clave="descubrimiento",
        grupo="msx-exclusive",
        titulo="El Descubrimiento de América",
        anio=1987,
        repo="https://github.com/antxiko/Descubrimiento-disassembly",
        web="https://antxiko.github.io/Descubrimiento-disassembly/",
        meta=dict(
            en="Gema / OMK Software &middot; MSX &middot; 66,371-byte cassette",
            es="Gema / OMK Software &middot; MSX &middot; cinta de 66.371 bytes",
        ),
        claim=dict(
            en="The tape carries not one program but <b>two, and both live at "
               "the same addresses</b> &mdash; which is why this is five "
               "listings and not one. The BIOS never reads them: a "
               "<b>88-instruction loader</b> that outlives both halves pulls "
               "them off the tape by hand, and the two bytes at <b>0xD300 are "
               "not code but a pointer</b> back to it. The second half plays "
               "out inside a <b>128&times;52 tile cutaway of the caravel</b>, "
               "with the cargo you bought drawn stowed in the hold.",
            es="La cinta no trae un programa sino <b>dos, y los dos viven en "
               "las mismas direcciones</b> &mdash;por eso son cinco listados y "
               "no uno&mdash;. La BIOS no los lee: los saca de la cinta a mano "
               "un <b>cargador de 88 instrucciones</b> que sobrevive a las dos "
               "mitades, y los dos bytes de <b>0xD300 no son código sino un "
               "puntero</b> de vuelta a él. La segunda parte transcurre dentro "
               "de un <b>plano de la carabela de 128&times;52 baldosas</b>, "
               "con la carga que compraste dibujada estibada en la bodega.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(66016, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; <b>five listings</b>, the whole tape "
                          f"<b>byte for byte</b> &middot; {cif(15504, i)} of "
                          f"code, {cif(50512, i)} of data &middot; "
                          f"{cif(733, i)} routines &middot; commented at "
                          f"<b>26.7%</b>, no routine below 10%"),
            es=lambda i: (f"{cif(66016, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; <b>cinco listados</b>, la cinta entera "
                          f"<b>byte a byte</b> &middot; {cif(15504, i)} de "
                          f"código, {cif(50512, i)} de datos &middot; "
                          f"{cif(733, i)} rutinas &middot; comentado al "
                          f"<b>26,7 %</b>, ninguna rutina por debajo del 10 %"),
        ),
        nota=dict(
            en="7,564 bytes on this tape are read by nobody: the tape records "
               "fixed-size blocks, so whatever was in memory got recorded "
               "behind the program.",
            es="7.564 bytes de esta cinta no los lee nadie: los bloques son de "
               "tamaño fijo, así que detrás del programa se grabó lo que "
               "hubiera en memoria.",
        ),
    ),
    dict(
        clave="skicommand",
        grupo="casio",
        titulo='Ski Command',
        anio=1984,
        repo="https://github.com/antxiko/SkiCommand-disassembly",
        web="https://antxiko.github.io/SkiCommand-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 16 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="A commando skis downhill between trees, enemy skiers and a flying machine that drops things from the air: the course and its four stretches of snow, the bonus and the title from the ROM's bytes, checked dot by dot against openMSX; the game, the jump, the bends, the flying machine, the crash and the bonus played in GIF, and the six tunes from its own engine, identical to openMSX frame by frame.",
            es='Un comando baja esquiando entre &aacute;rboles, esquiadores enemigos y un aparato que suelta cosas desde el aire: la pista y sus cuatro tramos de nieve, el bonus y el t&iacute;tulo desde los bytes de la ROM, cotejados punto a punto con openMSX; la partida, el salto, las curvas, el aparato, la ca&iacute;da y el bonus jugados en GIF, y las seis m&uacute;sicas de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(6260, i)} of code, {cif(10124, i)} of data "
                          f"&middot; {cif(326, i)} routines &middot; commented "
                          f"to <b>40.8%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(6260, i)} de código, {cif(10124, i)} de datos "
                          f"&middot; {cif(326, i)} rutinas &middot; comentado "
                          f"al <b>40,8 %</b>"),
        ),
        nota=dict(
            en='The logo, the title, the course with its four stretches of snow and the bonus come from running the ROM, checked dot by dot against openMSX; the game, the jump, the bends, the flying machine, the crash, PATTERN CLEAR, the bonus and GAME OVER, played in GIF; the six tunes, from its own sound engine and identical to openMSX frame by frame.',
            es='El logotipo, el título, la pista con sus cuatro tramos de nieve y el bonus salen de ejecutar la ROM, cotejados punto a punto con openMSX; la partida, el salto, las curvas, el aparato, la caída, PATTERN CLEAR, el bonus y el GAME OVER, jugados en GIF; las seis músicas, de su propio motor de sonido e idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="excitingbaseball",
        grupo="casio",
        titulo='Exciting Baseball',
        anio=1984,
        repo="https://github.com/antxiko/ExcitingBaseball-disassembly",
        web="https://antxiko.github.io/ExcitingBaseball-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 16 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="The Japanese high-school baseball tournament, against the computer or between two: the bracket of the eight regions, the pitcher, the timed swing, the runners, the fielders drawn in tiles and the computer playing with its own joystick; the screens from the ROM's bytes, checked against openMSX; the plays in GIF and the four tunes from its own engine, identical to openMSX frame by frame.",
            es='El torneo de b&eacute;isbol de los institutos japoneses, contra el ordenador o entre dos: el cuadro de las ocho regiones, el lanzador, el swing a tiempo, los corredores, la defensa en casillas y el ordenador que juega con su propio mando; las pantallas desde los bytes de la ROM, cotejadas con openMSX; las jugadas en GIF y las cuatro m&uacute;sicas de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(11827, i)} of code, {cif(4557, i)} of data "
                          f"&middot; {cif(706, i)} routines &middot; commented "
                          f"to <b>42.4%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(11827, i)} de código, {cif(4557, i)} de datos "
                          f"&middot; {cif(706, i)} rutinas &middot; comentado "
                          f"al <b>42,4 %</b>"),
        ),
        nota=dict(
            en='The selection, the field, the tournament bracket and the region choice come from running the ROM, checked against openMSX; the pitch, the hit, the plays, CHANGE and a run, played in GIF; the four tunes, from its own sound engine and identical to openMSX frame by frame.',
            es='La selección, el campo, el cuadro del torneo y la elección de región salen de ejecutar la ROM, cotejados con openMSX; el lanzamiento, el bateo, las jugadas, el CHANGE y una carrera, jugados en GIF; las cuatro músicas, de su propio motor de sonido e idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="excitingjockey",
        grupo="casio",
        titulo='Exciting Jockey',
        anio=1984,
        repo="https://github.com/antxiko/ExcitingJockey-disassembly",
        web="https://antxiko.github.io/ExcitingJockey-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 16 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="Steeplechase with four horses: riding one with the whip and the jump, or betting between one and four players on the pairs that finish first and second. The nine races, the fences, the water jumps and the shrubs, the falls and the thrown jockey, the odds that come from each horse's strength; the screen from the ROM's bytes, checked against openMSX; the races in GIF and the seven tunes from its own engine, identical to openMSX frame by frame.",
            es='Carreras de obst&aacute;culos con cuatro caballos: llevar uno con el l&aacute;tigo y el salto, o apostar entre uno y cuatro jugadores a las parejas que llegan primero y segundo. Las nueve carreras, las vallas, las r&iacute;as y las matas, las ca&iacute;das y el jinete despedido, las cuotas que salen de la fuerza de cada caballo; la pantalla desde los bytes de la ROM, cotejada con openMSX; las carreras en GIF y las siete m&uacute;sicas de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(9039, i)} of code, {cif(7345, i)} of data "
                          f"&middot; {cif(505, i)} routines &middot; commented "
                          f"to <b>42.4%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(9039, i)} de código, {cif(7345, i)} de datos "
                          f"&middot; {cif(505, i)} rutinas &middot; comentado "
                          f"al <b>42,4 %</b>"),
        ),
        nota=dict(
            en='The selection comes from running the ROM, checked against openMSX; the start, the jump, the fall, the shrub, the finish, the bets and the payout, played in GIF; the seven tunes, from its own sound engine and identical to openMSX frame by frame.',
            es='La selección sale de ejecutar la ROM, cotejada con openMSX; la salida, el salto, la caída, la mata, la meta, las apuestas y el pago, jugados en GIF; las siete músicas, de su propio motor de sonido e idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="pachinkoufo",
        grupo="casio",
        titulo='Pachinko U.F.O.',
        anio=1984,
        repo="https://github.com/antxiko/PachinkoUFO-disassembly",
        web="https://antxiko.github.io/PachinkoUFO-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 16 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="A pachinko machine, then another and another: the one whose centre opens, the one with the slot machine and the one with the UFOs. The strength of each ball, the pins in a bitmap whose half is a mirror, the pockets, the V, the openings and the big UFO; the title from the ROM's bytes, checked against openMSX; the three machines in GIF and the four tunes from its own engine, identical to openMSX frame by frame.",
            es='Una m&aacute;quina de pachinko, y luego otra y otra: la del centro que se abre, la del tragaperras y la de los OVNIs. La fuerza de cada bola, los clavos en un mapa de bits con su mitad en espejo, los agujeros, la V, las aperturas y el OVNI grande; el t&iacute;tulo desde los bytes de la ROM, cotejado con openMSX; las tres m&aacute;quinas en GIF y las cuatro m&uacute;sicas de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(5591, i)} of code, {cif(10793, i)} of data "
                          f"&middot; {cif(372, i)} routines &middot; commented "
                          f"to <b>42.0%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(5591, i)} de código, {cif(10793, i)} de datos "
                          f"&middot; {cif(372, i)} rutinas &middot; comentado "
                          f"al <b>42,0 %</b>"),
        ),
        nota=dict(
            en='The title comes from running the ROM, checked against openMSX; the three machines, the shot, the centre that opens and the UFOs, played in GIF; the four tunes, from its own sound engine and identical to openMSX frame by frame.',
            es='El título sale de ejecutar la ROM, cotejado con openMSX; las tres máquinas, el tiro, el centro que se abre y los OVNIs, jugados en GIF; las cuatro músicas, de su propio motor de sonido e idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="carfighter",
        grupo="casio",
        titulo='Car Fighter',
        anio=1985,
        repo="https://github.com/antxiko/CarFighter-disassembly",
        web="https://antxiko.github.io/CarFighter-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 16 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="From San Francisco to Washington by road, in eight zones: the fuel burnt according to the speed, the crashes from 130 km/h up, the cars that chase, the truck that takes three bombs and the map between zones. The title from the ROM's bytes, checked against openMSX; the eight zones, the map, the crashes, CHECK POINT and GOAL in GIF, and the four tunes from its own engine, identical to openMSX frame by frame.",
            es='De San Francisco a Washington por carretera, en ocho zonas: la gasolina que se gasta seg&uacute;n la velocidad, los choques a partir de 130 km/h, los coches que persiguen, el cami&oacute;n que aguanta tres bombas y el mapa entre zona y zona. El t&iacute;tulo desde los bytes de la ROM, cotejado con openMSX; las ocho zonas, el mapa, los choques, CHECK POINT y GOAL en GIF, y las cuatro m&uacute;sicas de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(7865, i)} of code, {cif(8519, i)} of data "
                          f"&middot; {cif(522, i)} routines &middot; commented "
                          f"to <b>40.7%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(7865, i)} de código, {cif(8519, i)} de datos "
                          f"&middot; {cif(522, i)} rutinas &middot; comentado "
                          f"al <b>40,7 %</b>"),
        ),
        nota=dict(
            en='The title comes from running the ROM, checked against openMSX; the eight zones, the map, the crashes, the truck, CHECK POINT and GOAL, played in GIF; the four tunes, from its own sound engine and identical to openMSX frame by frame.',
            es='El título sale de ejecutar la ROM, cotejado con openMSX; las ocho zonas, el mapa, los choques, el camión, CHECK POINT y GOAL, jugados en GIF; las cuatro músicas, de su propio motor de sonido e idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="iceworld",
        grupo="casio",
        titulo='Ice World',
        anio=1985,
        repo="https://github.com/antxiko/IceWorld-disassembly",
        web="https://antxiko.github.io/IceWorld-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 16 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="Fifty mazes of ice: the hammer that breaks blocks, the L-shaped pieces put together in pairs, the eggs that crack and the creatures that look for the hero. The ten keywords, the bonus stage every five and the end with its kanji; the title from the ROM's bytes, checked against openMSX; the game in GIF and the five tunes from its own engine, identical to openMSX frame by frame.",
            es='Cincuenta laberintos de hielo: el martillo que rompe bloques, las piezas en L que se juntan por parejas, los huevos que se rompen y los bichos que buscan al protagonista. Las diez contrase&ntilde;as, la fase de premio cada cinco y el final con sus kanji; el t&iacute;tulo desde los bytes de la ROM, cotejado con openMSX; la partida en GIF y las cinco m&uacute;sicas de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(8645, i)} of code, {cif(7739, i)} of data "
                          f"&middot; {cif(571, i)} routines &middot; commented "
                          f"to <b>41.8%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(8645, i)} de código, {cif(7739, i)} de datos "
                          f"&middot; {cif(571, i)} rutinas &middot; comentado "
                          f"al <b>41,8 %</b>"),
        ),
        nota=dict(
            en='The title comes from running the ROM, checked against openMSX; the KEYWORD, the stages, the hammer, the bonus stage and the end, played in GIF; the five tunes, from its own sound engine and identical to openMSX frame by frame.',
            es='El título sale de ejecutar la ROM, cotejado con openMSX; la KEYWORD, las fases, el martillo, la fase de premio y el final, jugados en GIF; las cinco músicas, de su propio motor de sonido e idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="iganinpouchou",
        grupo="casio",
        titulo='Iga Ninpouchou',
        anio=1985,
        repo="https://github.com/antxiko/IgaNinpouchou-disassembly",
        web="https://antxiko.github.io/IgaNinpouchou-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 16 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="A ninja breaks into a castle: in front of the wall he knocks down ten so the gate opens; inside, he pulls the cord of every kakejiku looking for the secret scroll, which is only in the last one, and climbs the tower. The maps of the five stages from RAM; the title from the ROM's bytes, checked against openMSX; the game in GIF and the five tunes from its own engine, identical to openMSX frame by frame.",
            es='Un ninja entra en un castillo: delante de la muralla tumba a diez para que se abra la puerta; dentro, tira del cord&oacute;n de cada kakejiku buscando el rollo secreto, que solo est&aacute; en el &uacute;ltimo, y sube por la torre. Los mapas de las cinco fases desde la RAM; el t&iacute;tulo desde los bytes de la ROM, cotejado con openMSX; la partida en GIF y las cinco m&uacute;sicas de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(9296, i)} of code, {cif(7088, i)} of data "
                          f"&middot; {cif(644, i)} routines &middot; commented "
                          f"to <b>40.6%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(9296, i)} de código, {cif(7088, i)} de datos "
                          f"&middot; {cif(644, i)} rutinas &middot; comentado "
                          f"al <b>40,6 %</b>"),
        ),
        nota=dict(
            en='The title comes from running the ROM, checked against openMSX; the maps of the five stages from RAM; the gate, the kakejiku and the secret scroll, the doors and the tower, played in GIF; the five tunes, from its own sound engine and identical to openMSX frame by frame.',
            es='El título sale de ejecutar la ROM, cotejado con openMSX; los mapas de las cinco fases, desde la RAM; la puerta, los kakejiku y el rollo secreto, las puertas y la torre, jugados en GIF; las cinco músicas, de su propio motor de sonido e idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="exoidez",
        grupo="casio",
        titulo='Exoide-Z',
        anio=1986,
        repo="https://github.com/antxiko/ExoideZ-disassembly",
        web="https://antxiko.github.io/ExoideZ-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 16 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en="A ship flies up a space station that the game builds piece by piece, shoots the waves and the ground targets, spins three capsules and at the end turns into a robot to break the big robot with its fists; the whole game runs in the interrupt, with 23 tasks. The title from the ROM's bytes, checked against openMSX; the stations built with its own code; the game in GIF and the five tunes from its own engine, identical to openMSX frame by frame.",
            es='Una nave sube por una estaci&oacute;n espacial que el juego monta trozo a trozo, dispara a las oleadas y a los blancos del suelo, gira tres c&aacute;psulas y al final se transforma en robot para romper a pu&ntilde;etazos al robot grande; todo el juego corre en la interrupci&oacute;n, con 23 tareas. El t&iacute;tulo desde los bytes de la ROM, cotejado con openMSX; las estaciones montadas con su c&oacute;digo; la partida en GIF y las cinco m&uacute;sicas de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(9611, i)} of code, {cif(6773, i)} of data "
                          f"&middot; {cif(487, i)} routines &middot; commented "
                          f"to <b>40.4%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(9611, i)} de código, {cif(6773, i)} de datos "
                          f"&middot; {cif(487, i)} rutinas &middot; comentado "
                          f"al <b>40,4 %</b>"),
        ),
        nota=dict(
            en="The title comes from running the ROM, checked against openMSX; the stations built with the ROM's own code; the waves, the capsules, the transformation, the big robot and the count, played in GIF; the five tunes, from its own sound engine and identical to openMSX frame by frame.",
            es='El título sale de ejecutar la ROM, cotejado con openMSX; las estaciones, montadas con el propio código de la ROM; las oleadas, las cápsulas, la transformación, el robot grande y el recuento, jugados en GIF; las cinco músicas, de su propio motor de sonido e idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="shindobaddo",
        grupo="casio",
        titulo='Shindobaddo Nanatsu no Bouken',
        anio=1986,
        repo="https://github.com/antxiko/Shindobaddo-disassembly",
        web="https://antxiko.github.io/Shindobaddo-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 16 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 16 KB",
        ),
        claim=dict(
            en='Sindbad crosses seven islands of platforms and ladders, knocks his enemies down with his scimitar or with a somersault and, once he has felled the ones that open the island, looks for the way out; a giant bird carries him from island to island. The whole game runs in the interrupt. The title comes from running the ROM, checked against openMSX; the seven islands, from the recorded RAM; the game in GIF and the tunes from its own engine, identical to openMSX frame by frame.',
            es='Simbad recorre siete islas de plataformas y escaleras, derriba a sus enemigos con el alfanje o con un salto mortal y, cuando ha derribado a los que abren la isla, busca la salida; un p&aacute;jaro gigante lo lleva de isla en isla. Todo el juego corre en la interrupci&oacute;n. El t&iacute;tulo sale de ejecutar la ROM, cotejado con openMSX; las siete islas, de la RAM grabada; la partida en GIF y las m&uacute;sicas de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(10686, i)} of code, {cif(5698, i)} of data "
                          f"&middot; {cif(639, i)} routines &middot; commented "
                          f"to <b>40.7%</b>"),
            es=lambda i: (f"{cif(16384, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(10686, i)} de código, {cif(5698, i)} de datos "
                          f"&middot; {cif(639, i)} rutinas &middot; comentado "
                          f"al <b>40,7 %</b>"),
        ),
        nota=dict(
            en='The title comes from running the ROM, checked against openMSX; the seven islands, from the RAM the ROM builds; the scimitar, the somersault, the bird and the end of an island, played in GIF; the five tunes, from its own sound engine and identical to openMSX frame by frame.',
            es='El título sale de ejecutar la ROM, cotejado con openMSX; las siete islas, de la RAM que monta la ROM; el alfanje, el salto mortal, el pájaro y el final de una isla, jugados en GIF; las cinco músicas, de su propio motor de sonido e idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="eaglefighter",
        grupo="casio",
        titulo='Eagle Fighter',
        anio=1985,
        repo="https://github.com/antxiko/EagleFighter-disassembly",
        web="https://antxiko.github.io/EagleFighter-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 32 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en='A fighter takes off from a runway in perspective, shoots down the waves of enemy planes, comes back and lands; the fuel runs down and what is left is paid in points. Sixteen stages. The title comes from running the ROM, checked against openMSX; the game in GIF, played in openMSX by a pilot that takes off, fights and lands; the tunes, from its own engine; the four that play, identical to openMSX frame by frame.',
            es='Un caza despega de una pista en perspectiva, derriba las oleadas de aviones enemigos, vuelve y aterriza; el combustible se gasta y lo que queda se cobra en puntos. Diecis&eacute;is fases. El t&iacute;tulo sale de ejecutar la ROM, cotejado con openMSX; la partida en GIF, jugada en openMSX por un piloto que despega, combate y aterriza; las m&uacute;sicas, de su propio motor; las cuatro que suenan, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(9880, i)} of code, {cif(22888, i)} of data "
                          f"&middot; {cif(533, i)} routines &middot; commented "
                          f"to <b>40.0%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(9880, i)} de código, {cif(22888, i)} de datos "
                          f"&middot; {cif(533, i)} rutinas &middot; comentado "
                          f"al <b>40,0 %</b>"),
        ),
        nota=dict(
            en='The title comes from running the ROM, checked against openMSX; take-off, combat, landing, LANDING BONUS and GAME OVER, played in GIF by a pilot in openMSX; the five tunes, from its own sound engine; the four the game plays, identical to openMSX frame by frame.',
            es='El título sale de ejecutar la ROM, cotejado con openMSX; el despegue, el combate, el aterrizaje, LANDING BONUS y GAME OVER, jugados en GIF por un piloto en openMSX; las cinco músicas, de su propio motor de sonido; las cuatro que suenan, idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="exoidezarea5",
        grupo="casio",
        titulo='Exoide-Z Area 5',
        anio=1986,
        repo="https://github.com/antxiko/ExoideZArea5-disassembly",
        web="https://antxiko.github.io/ExoideZArea5-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 32 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en='A ship climbs a long map of bases and stars, breaks the ground targets to charge T.POWER, stops the roulette and destroys the fortresses that close the stages: one, two and three; at the end, an enemy that pulls the ship into its core. The title comes from running the ROM, checked against openMSX point by point; the game in GIF, played in openMSX from start to end; the tunes, from its own engine, and the six heard in the recordings, identical to openMSX frame by frame.',
            es='Una nave sube por un mapa largo de bases y estrellas, rompe los objetos de tierra para cargar T.POWER, para la ruleta y destruye las fortalezas que cierran las fases: una, dos y tres; al final, un enemigo que atrae a la nave hacia su n&uacute;cleo. El t&iacute;tulo sale de ejecutar la ROM, cotejado con openMSX punto a punto; la partida en GIF, jugada en openMSX de principio a fin; las m&uacute;sicas, de su propio motor, y las seis que sonaron en las grabaciones, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(10969, i)} of code, {cif(21799, i)} of data "
                          f"&middot; {cif(608, i)} routines &middot; commented "
                          f"to <b>40.2%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(10969, i)} de código, {cif(21799, i)} de datos "
                          f"&middot; {cif(608, i)} rutinas &middot; comentado "
                          f"al <b>40,2 %</b>"),
        ),
        nota=dict(
            en='The title comes from running the ROM, checked against openMSX point by point; the CASIO intro, the credits, the demo, the four stages, the roulette, the fortresses, the enemy at the end and GAME OVER, played in GIF in openMSX; the seven tunes, from its own sound engine; the six heard in the recordings, identical to openMSX frame by frame.',
            es='El título sale de ejecutar la ROM, cotejado con openMSX punto a punto; la presentación de CASIO, los créditos, la demostración, las cuatro fases, la ruleta, las fortalezas, el enemigo del final y GAME OVER, jugados en GIF en openMSX; las siete músicas, de su propio motor de sonido; las seis que sonaron en las grabaciones, idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="igamangetsu",
        grupo="casio",
        titulo='Iga Ninpouchou Mangetsu-jou no Tatakai',
        anio=1986,
        repo="https://github.com/antxiko/IgaNinpouchouMangetsujou-disassembly",
        web="https://antxiko.github.io/IgaNinpouchouMangetsujou-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 32 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en='An Iga ninja crosses the bridge, gets into the castle and climbs to its tower: seven stages, three rounds and a moon that works as a clock. With the first Iga Ninpouchou in the other slot, the moon stops. The title comes from running the ROM, checked against openMSX point by point; the game in GIF, played in openMSX; the five tunes, from its own engine, identical to openMSX frame by frame.',
            es='Un ninja de Iga cruza el puente, entra en el castillo y sube hasta su torre: siete fases, tres vueltas y una luna que hace de reloj. Con el primer Iga Ninpouchou puesto en el otro slot, la luna se para. El t&iacute;tulo sale de ejecutar la ROM, cotejado con openMSX punto a punto; la partida en GIF, jugada en openMSX; las cinco m&uacute;sicas, de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(10863, i)} of code, {cif(21905, i)} of data "
                          f"&middot; {cif(631, i)} routines &middot; commented "
                          f"to <b>46.2%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(10863, i)} de código, {cif(21905, i)} de datos "
                          f"&middot; {cif(631, i)} rutinas &middot; comentado "
                          f"al <b>46,2 %</b>"),
        ),
        nota=dict(
            en='The title comes from running the ROM, checked against openMSX point by point; the CASIO intro, the demo, the seven stages, a chest, the boss and IGA2, the ending, the two cartridges, STOP, F1 and the continue trick, played in GIF in openMSX; the five tunes, from its own sound engine, identical to openMSX frame by frame.',
            es='El título sale de ejecutar la ROM, cotejado con openMSX punto a punto; la presentación de CASIO, la demostración, las siete fases, un cofre, el jefe e IGA2, el final, los dos cartuchos, STOP, F1 y el truco de continuar, jugados en GIF en openMSX; las cinco músicas, de su propio motor de sonido, idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="koneko",
        grupo="casio",
        titulo='Koneko no Daibouken',
        anio=1986,
        repo="https://github.com/antxiko/KonekoNoDaibouken-disassembly",
        web="https://antxiko.github.io/KonekoNoDaibouken-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 32 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en='A kitten crosses three towns, PEACH, APPLE and LEMON, of six stages each: meadows, forests, waterfalls, lakes, bricks and cities, against the clock, jumping and throwing what it finds; at the end of each stage a balloon rises, and the last three spell CAT. The title comes from running the ROM, checked against openMSX point by point; the game in GIF, played in openMSX; the five tunes, from its own engine, identical to openMSX frame by frame.',
            es='Un gatito cruza tres pueblos, PEACH, APPLE y LEMON, de seis fases cada uno: prados, bosques, cascadas, lagos, ladrillos y ciudades, contra el reloj, saltando y tirando lo que encuentra; al final de cada fase sube un globo, y los tres &uacute;ltimos dicen CAT. El t&iacute;tulo sale de ejecutar la ROM, cotejado con openMSX punto a punto; la partida en GIF, jugada en openMSX; las cinco m&uacute;sicas, de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(10785, i)} of code, {cif(21983, i)} of data "
                          f"&middot; {cif(625, i)} routines &middot; commented "
                          f"to <b>41.9%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(10785, i)} de código, {cif(21983, i)} de datos "
                          f"&middot; {cif(625, i)} rutinas &middot; comentado "
                          f"al <b>41,9 %</b>"),
        ),
        nota=dict(
            en='The title comes from running the ROM, checked against openMSX point by point; the CASIO intro, the demo, the six scenes, a balloon, the end of a stage, a town cleared, the ending, STOP, F1 and the continue trick, played in GIF in openMSX; the five tunes, from its own sound engine, identical to openMSX frame by frame.',
            es='El título sale de ejecutar la ROM, cotejado con openMSX punto a punto; la presentación de CASIO, la demostración, las seis escenas, un globo, el final de una fase, un pueblo superado, el final, STOP, F1 y el truco de continuar, jugados en GIF en openMSX; las cinco músicas, de su propio motor de sonido, idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="moai",
        grupo="casio",
        titulo='Moai no Hihou',
        anio=1986,
        repo="https://github.com/antxiko/MoaiNoHihou-disassembly",
        web="https://antxiko.github.io/MoaiNoHihou-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 32 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en='Thirty-two mazes of rock, one per screen, with the exit at the top and a minute or more on the clock: the hero breaks the blocks with blows, they fall with whatever sits on them, he lays his own to climb and dodges the ones that walk, roll and fly; every fourth stage is a BONUS GAME. The title comes from running the ROM, checked against openMSX point by point; the game in GIF, played in openMSX; the five tunes, from its own engine, identical to openMSX frame by frame.',
            es='Treinta y dos laberintos de rocas, uno por pantalla, con la salida arriba y un minuto o m&aacute;s de reloj: el protagonista rompe a golpes los bloques, que caen con lo que tienen encima, pone los suyos para subir y esquiva a los que andan, ruedan y vuelan; cada cuarta fase es un BONUS GAME. El t&iacute;tulo sale de ejecutar la ROM, cotejado con openMSX punto a punto; la partida en GIF, jugada en openMSX; las cinco m&uacute;sicas, de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(11848, i)} of code, {cif(20920, i)} of data "
                          f"&middot; {cif(695, i)} routines &middot; commented "
                          f"to <b>42.1%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(11848, i)} de código, {cif(20920, i)} de datos "
                          f"&middot; {cif(695, i)} rutinas &middot; comentado "
                          f"al <b>42,1 %</b>"),
        ),
        nota=dict(
            en='The title comes from running the ROM, checked against openMSX point by point; the CASIO intro, the demo, the stages, the BONUS GAME, the ending, the stage select, STOP and F1, played in GIF in openMSX; the five tunes, from its own sound engine, identical to openMSX frame by frame.',
            es='El título sale de ejecutar la ROM, cotejado con openMSX punto a punto; la presentación de CASIO, la demostración, las fases, el BONUS GAME, el final, el selector de fase, STOP y F1, jugados en GIF en openMSX; las cinco músicas, de su propio motor de sonido, idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="stoneofwisdom",
        grupo="casio",
        titulo='The Stone of Wisdom',
        anio=1986,
        repo="https://github.com/antxiko/StoneOfWisdom-disassembly",
        web="https://antxiko.github.io/StoneOfWisdom-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 32 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en='Fifty-eight rooms seen from above, in four scenes: the hero throws his weapon, opens chests, breaks blocks, buys hieroglyphs with stones and looks in every scene for the stone that gives him a title, which is also the password to come back; at the end, the sage. The title and the 58 rooms come from running the ROM (the title, checked against openMSX point by point); the game in GIF, played in openMSX; the nine tunes that play, from its own engine, identical to openMSX frame by frame.',
            es='Cincuenta y ocho salas vistas desde arriba, en cuatro escenas: el protagonista lanza su arma, abre cofres, rompe bloques, compra jerogl&iacute;ficos con piedras y busca en cada escena la piedra que le da un t&iacute;tulo, que es tambi&eacute;n la contrase&ntilde;a para volver; al final, el sabio. El t&iacute;tulo y las 58 salas salen de ejecutar la ROM (el t&iacute;tulo, cotejado con openMSX punto a punto); la partida en GIF, jugada en openMSX; las nueve m&uacute;sicas que suenan, de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(12649, i)} of code, {cif(20119, i)} of data "
                          f"&middot; {cif(672, i)} routines &middot; commented "
                          f"to <b>41.6%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(12649, i)} de código, {cif(20119, i)} de datos "
                          f"&middot; {cif(672, i)} rutinas &middot; comentado "
                          f"al <b>41,6 %</b>"),
        ),
        nota=dict(
            en="The title comes from running the ROM, checked against openMSX point by point; the 58 rooms, from running their builder; the CASIO intro, the demo, the password, the game, the shop, the scene's stone, the sage and both endings, played in GIF in openMSX; the nine tunes that play, from its own sound engine, identical to openMSX frame by frame.",
            es='El título sale de ejecutar la ROM, cotejado con openMSX punto a punto; las 58 salas, de ejecutar su montaje; la presentación de CASIO, la demostración, la contraseña, la partida, la tienda, la piedra de la escena, el sabio y los dos finales, jugados en GIF en openMSX; las nueve músicas que suenan, de su propio motor de sonido, idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="sealofhades",
        grupo="casio",
        titulo='The Seal of Hades',
        anio=1986,
        repo="https://github.com/antxiko/SealOfHades-disassembly",
        web="https://antxiko.github.io/SealOfHades-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 32 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en="A shoot-'em-up on foot, going up: Leon shoots, breaks the ground blocks to get what they keep, watches his air and his power, and at the end of each of the six scenes beats the stone guardian. If he finds The Stone of Wisdom in another slot, he starts stronger. The title comes from running the ROM, checked against openMSX point by point; the game in GIF, played in openMSX; the twelve tunes that play, from its own engine, identical to openMSX frame by frame.",
            es='Un matamarcianos a pie, hacia arriba: Leon dispara, rompe los bloques del suelo para sacar lo que guardan, vigila el aire y la fuerza, y al final de cada una de las seis escenas vence al guardi&aacute;n de piedra. Si encuentra The Stone of Wisdom en otro slot, empieza m&aacute;s fuerte. El t&iacute;tulo sale de ejecutar la ROM, cotejado con openMSX punto a punto; la partida en GIF, jugada en openMSX; las doce m&uacute;sicas que suenan, de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(9874, i)} of code, {cif(22894, i)} of data "
                          f"&middot; {cif(612, i)} routines &middot; commented "
                          f"to <b>41.5%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(9874, i)} de código, {cif(22894, i)} de datos "
                          f"&middot; {cif(612, i)} rutinas &middot; comentado "
                          f"al <b>41,5 %</b>"),
        ),
        nota=dict(
            en='The title comes from running the ROM, checked against openMSX point by point; the CASIO intro, the demo, the game, the guardian, the six scenes and the ending, played in GIF in openMSX; the twelve tunes that play, from its own sound engine, identical to openMSX frame by frame.',
            es='El título sale de ejecutar la ROM, cotejado con openMSX punto a punto; la presentación de CASIO, la demostración, la partida, el guardián, las seis escenas y el final, jugados en GIF en openMSX; las doce músicas que suenan, de su propio motor de sonido, idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="youkaiyashiki",
        grupo="casio",
        titulo='Youkai Yashiki',
        anio=1986,
        repo="https://github.com/antxiko/YoukaiYashiki-disassembly",
        web="https://antxiko.github.io/YoukaiYashiki-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 32 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en='A platform game through five haunted places, from the graveyard to the mansion, screen by screen by ladders and doors: the hero jumps, throws his weapon at the y&#333;kai, picks up what he finds and in each place beats the event that guards it. The title comes from running the ROM, checked against openMSX point by point; the game in GIF, played in openMSX; the tunes, from its own engine, identical to openMSX frame by frame in those that play in the recordings.',
            es='Un juego de plataformas por cinco lugares encantados, del cementerio a la mansi&oacute;n, pantalla a pantalla por escaleras y puertas: el protagonista salta, lanza su arma contra los y&#333;kai, recoge lo que encuentra y en cada sala vence al suceso que la guarda. El t&iacute;tulo sale de ejecutar la ROM, cotejado con openMSX punto a punto; la partida en GIF, jugada en openMSX; las m&uacute;sicas, de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro en las que suenan en las grabaciones.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(14711, i)} of code, {cif(18057, i)} of data "
                          f"&middot; {cif(878, i)} routines &middot; commented "
                          f"to <b>40.5%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(14711, i)} de código, {cif(18057, i)} de datos "
                          f"&middot; {cif(878, i)} rutinas &middot; comentado "
                          f"al <b>40,5 %</b>"),
        ),
        nota=dict(
            en='The title comes from running the ROM, checked against openMSX point by point; the CASIO intro, the demo, the game, GAME OVER and the five places, played in GIF in openMSX; the ten tunes, from its own sound engine, the five that play in the recordings identical to openMSX frame by frame.',
            es='El título sale de ejecutar la ROM, cotejado con openMSX punto a punto; la presentación de CASIO, la demostración, la partida, GAME OVER y los cinco lugares, jugados en GIF en openMSX; las diez músicas, de su propio motor de sonido, y las cinco que suenan en las grabaciones idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="issunboushi",
        grupo="casio",
        titulo='Issun-boushi no Donnamondai',
        anio=1987,
        repo="https://github.com/antxiko/IssunBoushi-disassembly",
        web="https://antxiko.github.io/IssunBoushi-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 32 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en='Issun-b&#333;shi, the one-inch boy of the tale, goes up the river in his bowl: he dodges logs, skewers fish, birds and whatever comes out of the bank, picks up what they leave and, once ashore, takes on the oni of each scene. Five scenes and an ending. The title comes from running the ROM, checked against openMSX point by point; the game in GIF, played in openMSX; the eight tunes, from its own engine, identical to openMSX frame by frame.',
            es='Issun-b&#333;shi, el ni&ntilde;o de una pulgada del cuento, sube el r&iacute;o en su cuenco: esquiva troncos, ensarta peces, p&aacute;jaros y lo que sale de la orilla, recoge lo que dejan y, al llegar a tierra, se las ve con el oni de cada escena. Cinco escenas y un final. El t&iacute;tulo sale de ejecutar la ROM, cotejado con openMSX punto a punto; la partida en GIF, jugada en openMSX; las ocho m&uacute;sicas, de su propio motor, id&eacute;nticas a openMSX cuadro a cuadro.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(8488, i)} of code, {cif(24280, i)} of data "
                          f"&middot; {cif(483, i)} routines &middot; commented "
                          f"to <b>60.6%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(8488, i)} de código, {cif(24280, i)} de datos "
                          f"&middot; {cif(483, i)} rutinas &middot; comentado "
                          f"al <b>60,6 %</b>"),
        ),
        nota=dict(
            en='The title comes from running the ROM, checked against openMSX point by point; the CASIO intro, the demo, the river, GAME OVER, the five oni and the ending, played in GIF in openMSX; the eight tunes, from its own sound engine, identical to openMSX frame by frame.',
            es='El título sale de ejecutar la ROM, cotejado con openMSX punto a punto; la presentación de CASIO, la demostración, el río, GAME OVER, los cinco oni y el final, jugados en GIF en openMSX; las ocho músicas, de su propio motor de sonido, idénticas a openMSX cuadro a cuadro.',
        ),
    ),
    dict(
        clave="gameland",
        grupo="casio",
        titulo='Game Land',
        anio=1984,
        repo="https://github.com/antxiko/GameLand-disassembly",
        web="https://antxiko.github.io/GameLand-disassembly/",
        meta=dict(
            en="Casio &middot; MSX &middot; 32 KB cartridge",
            es="Casio &middot; MSX &middot; cartucho de 32 KB",
        ),
        claim=dict(
            en='Game Land is not a game: it is a cartridge for making games without programming. You pick the kind (a shooting game or a maze) and the background, draw it with LINE, BOX, CIRCLE and PAINT, make the characters dot by dot or from its 20 samples, compose the tunes on a staff, decide how each one moves and play it; then you save it to tape. Here it is, all of it, from the inside: 26,084 bytes of code, with an engine that plays what you make and its own drawing library.',
            es='Game Land no es un juego: es un cartucho para hacer juegos sin programar. Se elige la clase (de combate o de laberinto) y el fondo, se dibuja con LINE, BOX, CIRCLE y PAINT, se hacen los personajes punto a punto o con sus 20 muestras, se componen las m&uacute;sicas en un pentagrama, se decide c&oacute;mo se mueve cada uno y se juega; despu&eacute;s se guarda en cinta. Aqu&iacute; est&aacute; entero por dentro: 26.084 bytes de c&oacute;digo, con un motor que juega lo que se hace y una biblioteca de dibujo propia.',
        ),
        datos=dict(
            en=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> unexplained "
                          f"&middot; reassembles <b>byte for byte</b> &middot; "
                          f"{cif(26084, i)} of code, {cif(6684, i)} of data "
                          f"&middot; {cif(1904, i)} routines &middot; commented "
                          f"to <b>46.0%</b>"),
            es=lambda i: (f"{cif(32768, i)} bytes &middot; <b>0</b> sin explicar "
                          f"&middot; reensambla <b>byte a byte</b> &middot; "
                          f"{cif(26084, i)} de código, {cif(6684, i)} de datos "
                          f"&middot; {cif(1904, i)} rutinas &middot; comentado "
                          f"al <b>46,0 %</b>"),
        ),
        nota=dict(
            en='The intro, the menus, a background drawn with its tools and two characters from its samples, recorded in openMSX on a Casio PV-16 with a script taken from the listing; the menus in Japanese and translated; the four sample tunes from its own sound engine, the title one identical to openMSX frame by frame.',
            es='La presentación, los menús, un fondo dibujado con sus herramientas y dos personajes con sus muestras, grabados en openMSX en un Casio PV-16 con un guion sacado del listado; los menús en japonés y traducidos; las cuatro músicas de muestra de su propio motor de sonido, la del título idéntica a openMSX cuadro a cuadro.',
        ),
    ),
]

# Los disquetes de Konami (catalogo RA) van en su propio grupo, detras de los cartuchos.
# Los desensamblados van en tres grupos, cada uno una parte de su seccion. Aqui
# esta el orden y el rotulo de cada grupo; a que grupo va cada juego lo dice el
# propio juego en 'grupo'. Un grupo que no este aqui, o que se quede sin juegos,
# para la generacion (ver comprueba()).
GRUPOS = [
    dict(id="konami", titulo=dict(en="Konami", es="Konami")),
    dict(id="konami-disco", titulo=dict(en="Konami on disk", es="Konami en disquete")),
    dict(id="konami-otros", titulo=dict(en="Konami, published by others",
                                        es="Konami, publicados por otros")),
    dict(id="compile", titulo=dict(en="Compile", es="Compile")),
    dict(id="capcom", titulo=dict(en="Capcom", es="Capcom")),
    dict(id="pony-canyon", titulo=dict(en="Pony Canyon", es="Pony Canyon")),
    dict(id="toho", titulo=dict(en="Toho", es="Toho")),
    dict(id="namcot", titulo=dict(en="Namcot", es="Namcot")),
    dict(id="bit2", titulo=dict(en="Bit&sup2;", es="Bit&sup2;")),
    dict(id="opera", titulo=dict(en="Opera Soft", es="Opera Soft")),
    dict(id="zigurat", titulo=dict(en="Zigurat", es="Zigurat")),
    dict(id="dinamic", titulo=dict(en="Dinamic", es="Dinamic")),
    dict(id="bps", titulo=dict(en="Bullet-Proof Software", es="Bullet-Proof Software")),
    dict(id="hal", titulo=dict(en="HAL Laboratory", es="HAL Laboratory")),
    dict(id="sony", titulo=dict(en="Sony", es="Sony")),
    dict(id="hertz", titulo=dict(en="Hertz", es="Hertz")),
    dict(id="packinvideo", titulo=dict(en="Pack-In-Video", es="Pack-In-Video")),
    dict(id="msx-exclusive", titulo=dict(en="MSX Exclusive", es="Exclusivos de MSX")),
    dict(id="ports", titulo=dict(en="Ports", es="Conversiones")),
    dict(id="casio", titulo=dict(en="Casio", es="Casio")),
]


def rc_de(p):
    """El numero de catalogo, como (serie, numero), o None si no lleva.

    Sale del campo 'meta', que es donde ya esta escrito -"RC-743"- para que no
    haya que apuntarlo dos veces y se puedan desincronizar. Los cartuchos son la
    serie RC (0); los disquetes, la RA (1, "RA003" en Generation MSX), y van
    detras de todos los cartuchos: mezclar las dos series seria inventar fechas.
    """
    m = re.search(r"R([CA])-?(\d+)", p["meta"]["es"])
    return ("CA".index(m.group(1)), int(m.group(2))) if m else None


def del_grupo(gid):
    """Los juegos de un grupo, y los de Konami POR NUMERO DE CATALOGO.

    Konami numero sus cartuchos de MSX del RC-700 en adelante y ese numero es
    casi el orden en que salieron, asi que ordenar por el cuenta la historia
    del catalogo en vez del orden en que se fueron desmontando aqui.

    La regla es de datos y no una lista a mano: se ordena el grupo en el que
    TODOS los juegos llevan RC, que hoy es Konami y solo Konami -los otros dos
    grupos no son de Konami y no tienen catalogo-. Si algun dia entra un juego
    de Konami sin RC, el grupo vuelve al orden en que esta escrito en vez de
    colar ese juego al principio o al final por un valor inventado.
    """
    ps = [p for p in DESENSAMBLADOS if p.get("grupo") == gid]
    rcs = [rc_de(p) for p in ps]
    if ps and all(rc is not None for rc in rcs):
        return [p for _rc, _i, p in sorted(zip(rcs, range(len(ps)), ps))]
    return ps


def es_cinta(p):
    return "cinta" in p["meta"]["es"]


def es_disco(p):
    return "disquete" in p["meta"]["es"]


# LOS PARCHES. Otra clase de proyecto: aqui no se documenta un cartucho, se
# MODIFICA. Van en su propia seccion y NO cuentan en las cifras de la serie de
# desensamblados, que son de juegos desmontados.
PARCHES = [
    dict(
        clave="fred-msx1", titulo="Fred &mdash; ZX Spectrum to MSX", anio=1984,
        repo="https://github.com/antxiko/Fred-MSX1",
        web="https://antxiko.github.io/Fred-MSX1/",
        meta=dict(
            en="Quicksilva &middot; MSX &middot; 64 KB ASCII16 cartridge &middot; IPS patch, unofficial",
            es="Quicksilva &middot; MSX &middot; cartucho ASCII16 de 64 KB &middot; parche IPS, extraoficial"),
        claim=dict(
            en=("The original Spectrum engine, converted into an MSX cartridge with a "
                "<b>native SCREEN 2 tile renderer</b>, VBlank presentation, redefinable "
                "keys and non-blocking PSG sound. Its tracking map now <b>scrolls around "
                "Fred</b>, marked with a red hardware sprite; objects cannot be generated "
                "on top of each other, and held fire delays repetition. The repository "
                "includes the <b>disassembly</b> and all patch sources."),
            es=("El motor original de Spectrum, convertido en cartucho de MSX con un "
                "<b>renderer nativo de tiles en SCREEN 2</b>, presentaci&oacute;n en VBlank, "
                "teclas redefinibles y sonido PSG sin bloquear el juego. El mapa de "
                "seguimiento ahora <b>se desplaza alrededor de Fred</b>, marcado con un "
                "sprite rojo; los objetos no pueden generarse uno encima de otro y el "
                "disparo mantenido retrasa la repetici&oacute;n. Incluye el "
                "<b>desensamblado</b> y todas las fuentes del parche.")),
        datos=dict(
            en=lambda i: ("<b>8,394</b>-byte IPS &middot; <b>64 KB</b> output &middot; "
                          "normalised user-supplied base &middot; no ROM distributed"),
            es=lambda i: ("IPS de <b>8.394</b> bytes &middot; resultado de <b>64 KB</b> "
                          "&middot; base normalizada aportada por el usuario &middot; no se "
                          "distribuye ninguna ROM")),
        nota=dict(
            en="completed from beginning to end by Araubi; automated openMSX tests; not tested on real hardware",
            es="completado de principio a fin por Araubi; pruebas autom&aacute;ticas en openMSX; no probado en hardware real")),
    dict(
        clave="ant-attack-msx1", titulo="Ant Attack &mdash; ZX Spectrum to MSX", anio=1983,
        repo="https://github.com/antxiko/Ant-Attack-MSX1",
        web="https://antxiko.github.io/Ant-Attack-MSX1/",
        meta=dict(
            en="Quicksilva &middot; MSX &middot; 64 KB ASCII16 cartridge &middot; IPS patch, unofficial",
            es="Quicksilva &middot; MSX &middot; cartucho ASCII16 de 64 KB &middot; parche IPS, extraoficial"),
        claim=dict(
            en=("The Spectrum engine running as an MSX cartridge, with <b>SCREEN 2, "
                "keyboard, menus and PSG</b> supplied by a native layer. The isometric "
                "renderer sends only changed cells to the VDP. It adds rotational or "
                "directional control, key redefinition, corrected camera tracking, a new "
                "HUD and beeper sequences adapted to the PSG. The repository includes "
                "the <b>disassembly</b> and patch sources."),
            es=("El motor de Spectrum funcionando como cartucho de MSX, con <b>SCREEN 2, "
                "teclado, men&uacute;s y PSG</b> aportados por una capa nativa. El renderer "
                "isom&eacute;trico solo env&iacute;a al VDP las casillas modificadas. A&ntilde;ade "
                "control rotatorio o direccional, redefinici&oacute;n de teclas, seguimiento "
                "de c&aacute;mara corregido, un HUD nuevo y las secuencias del beeper "
                "adaptadas al PSG. Incluye el <b>desensamblado</b> y las fuentes.")),
        datos=dict(
            en=lambda i: ("<b>13,974</b>-byte IPS &middot; <b>64 KB</b> output &middot; "
                          "normalised user-supplied base &middot; no ROM distributed"),
            es=lambda i: ("IPS de <b>13.974</b> bytes &middot; resultado de <b>64 KB</b> "
                          "&middot; base normalizada aportada por el usuario &middot; no se "
                          "distribuye ninguna ROM")),
        nota=dict(
            en="completed from beginning to end by Araubi; automated openMSX tests; not tested on real hardware",
            es="completado de principio a fin por Araubi; pruebas autom&aacute;ticas en openMSX; no probado en hardware real")),
    dict(
        clave="galious-yamanooto",
        titulo="The Maze of Galious &mdash; saves on the Yamanooto",
        anio=1987,
        repo="https://github.com/antxiko/Galious-Yamanooto-Patch",
        web="https://antxiko.github.io/Galious-Yamanooto-Patch/",
        meta=dict(
            en="Konami &middot; MSX &middot; 128 KB cartridge &middot; Yamanooto patch, unofficial",
            es="Konami &middot; MSX &middot; cartucho de 128 KB &middot; parche para el Yamanooto, extraoficial",
        ),
        claim=dict(
            en=("The game keeps your progress in a <b>45-letter password</b> that"
               " you have to write down. With the patch, in the password room "
               "you pick <b>one of three slots</b> and the game is saved to the "
               "cartridge&rsquo;s flash. On the title screen, L no longer takes "
               "you to the typing screen: you get the slot menu. What gets saved"
               " is those same 45 letters, and <b>the game checks them with its "
               "own checksum</b>, as if they had been typed. It also works on "
               "bladeba&rsquo;s <b>Maze of Galious Enhanced</b> (MSX2), and both "
               "come as IPS too."),
            es=("El juego guarda la partida en una <b>contraseña de 45 letras</b>"
               " que hay que apuntar a mano. Con el parche, en la sala de la "
               "contraseña se elige <b>un slot de los tres</b> y la partida se "
               "graba en la flash del cartucho. En el título, la L ya no lleva a"
               " teclear: sale el menú de slots. Lo que se graba son esas mismas"
               " 45 letras y <b>el juego las comprueba con su propia suma</b>, "
               "como si se tecleasen. También vale para el <b>Maze of Galious "
               "Enhanced</b> de bladeba (MSX2), y los dos vienen también como IPS."),
        ),
        datos=dict(
            en=lambda i: ("<b>87</b> bytes changed in <b>36</b> stretches &middot; <b>8 "
               "KB</b> driver &middot; 3 slots in <b>one 64 KB sector</b> "
               "&middot; Enhanced: <b>94</b> bytes in <b>10</b> stretches "
               "&middot; no ROM distributed"),
            es=lambda i: ("<b>87</b> bytes cambiados en <b>36</b> tramos &middot; driver de "
               "<b>8 KB</b> &middot; 3 slots en <b>un sector de 64 KB</b> "
               "&middot; Enhanced: <b>94</b> bytes en <b>10</b> tramos "
               "&middot; no se distribuye ninguna ROM"),
        ),
        nota=dict(
            en="tested in openMSX and on a real MSX with a Yamanooto, by pabibiris; the Enhanced, in openMSX",
            es="probado en openMSX y en un MSX real con un Yamanooto, por pabibiris; el Enhanced, en openMSX",
        ),
    ),
    dict(
        clave="metalgear-yamanooto",
        titulo="Metal Gear &mdash; saves on the Yamanooto",
        anio=1987,
        repo="https://github.com/antxiko/MetalGear-Yamanooto-Patch",
        web="https://antxiko.github.io/MetalGear-Yamanooto-Patch/",
        meta=dict(
            en="Konami &middot; MSX &middot; 128 KB cartridge &middot; Yamanooto patch, unofficial",
            es="Konami &middot; MSX &middot; cartucho de 128 KB &middot; parche para el Yamanooto, extraoficial",
        ),
        claim=dict(
            en=("Metal Gear saves to <b>tape</b>. The patch redirects the "
               "game&rsquo;s <b>20 calls</b> to the tape BIOS to a <b>virtual "
               "tape</b> in the cartridge&rsquo;s flash: the file name, "
               "SKIP/FOUND, VERIFY and the retries are still the game&rsquo;s "
               "own. It holds <b>3 saves</b>."),
            es=("Metal Gear graba en <b>cinta</b>. El parche desvía las <b>20 "
               "llamadas</b> del juego a la BIOS de la cinta hacia una <b>cinta "
               "virtual</b> en la flash del cartucho: el nombre del fichero, el "
               "SKIP/FOUND, el VERIFY y los reintentos siguen siendo los del "
               "juego. Caben <b>3 partidas</b>."),
        ),
        datos=dict(
            en=lambda i: ("<b>109</b> bytes changed in <b>34</b> stretches &middot; <b>8 "
               "KB</b> driver &middot; one <b>64 KB</b> sector &middot; no ROM "
               "distributed"),
            es=lambda i: ("<b>109</b> bytes cambiados en <b>34</b> tramos &middot; driver de"
               " <b>8 KB</b> &middot; un sector de <b>64 KB</b> &middot; no se "
               "distribuye ninguna ROM"),
        ),
        nota=dict(
            en="tested in openMSX on 2026-07-05: save at an elevator, switch off and load",
            es="probado en openMSX el 2026-07-05: grabar en un ascensor, apagar y cargar",
        ),
    ),
    dict(
        clave="metalgear2-yamanooto",
        titulo="Metal Gear 2: Solid Snake &mdash; saves on the Yamanooto",
        anio=1990,
        repo="https://github.com/antxiko/MetalGear2-Yamanooto-Patch",
        web="https://antxiko.github.io/MetalGear2-Yamanooto-Patch/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; 512 KB SCC cartridge &middot; Yamanooto patch, unofficial",
            es="Konami &middot; MSX2 &middot; cartucho de 512 KB con SCC &middot; parche para el Yamanooto, extraoficial",
        ),
        claim=dict(
            en=("Metal Gear 2 saves to the <b>Game Master 2</b> or to disk. The "
               "patch makes it believe the Game Master 2 is plugged in and "
               "<b>answers its calls itself</b>, writing the game&rsquo;s "
               "<b>three files</b> (SNAK1, SNAK2 and SNAK3) to the "
               "cartridge&rsquo;s flash. No Game Master 2, no disk drive."),
            es=("Metal Gear 2 graba en el <b>Game Master 2</b> o en disco. El "
               "parche le hace creer que tiene el Game Master 2 al lado y "
               "<b>contesta él</b> a sus llamadas, escribiendo en la flash del "
               "cartucho los <b>tres ficheros</b> del juego (SNAK1, SNAK2 y "
               "SNAK3). Ni Game Master 2 ni disquetera."),
        ),
        datos=dict(
            en=lambda i: ("<b>39</b> bytes changed in <b>3</b> stretches &middot; <b>8 "
               "KB</b> driver &middot; one <b>64 KB</b> sector &middot; no ROM "
               "distributed"),
            es=lambda i: ("<b>39</b> bytes cambiados en <b>3</b> tramos &middot; driver de "
               "<b>8 KB</b> &middot; un sector de <b>64 KB</b> &middot; no se "
               "distribuye ninguna ROM"),
        ),
        nota=dict(
            en="tested in openMSX",
            es="probado en openMSX",
        ),
    ),
    dict(
        clave="dunkshot-msx2",
        titulo="Dunk Shot &mdash; MSX2 patch",
        anio=1986,
        repo="https://github.com/antxiko/DunkShot-MSX2-Patch",
        web="https://antxiko.github.io/DunkShot-MSX2-Patch/",
        meta=dict(
            en="HAL Laboratory &middot; MSX2 &middot; 32 KB cartridge &middot; "
               "IPS patch, unofficial",
            es="HAL Laboratory &middot; MSX2 &middot; cartucho de 32 KB &middot; "
               "parche IPS, extraoficial",
        ),
        claim=dict(
            en="Every player is four sprites and the MSX draws four per line, "
               "so the game <b>sorts them by depth and shows the list and its "
               "reverse on alternate frames</b>: that is the flicker. An MSX2 "
               "draws eight. This takes the game to <b>SCREEN 4</b>, puts the "
               "sprite colour table and the attributes in the only free 1 KB "
               "block of VRAM and always shows the sorted list. The new code lives in "
               "the filler and in <b>three orphan routines</b> of the cartridge, "
               "not one pattern moves, and <b>on a first-generation MSX it plays as the "
               "original</b>.",
            es="Cada jugador son cuatro sprites y el MSX pinta cuatro por "
               "línea, así que el juego <b>los ordena por profundidad y enseña "
               "la lista y su inversa en cuadros alternos</b>: ese es el "
               "parpadeo. Un MSX2 pinta ocho. Esto lleva el juego a <b>SCREEN "
               "4</b>, pone la tabla de colores de sprite y los atributos en el "
               "único bloque de 1 KB libre de la VRAM y enseña siempre la lista ordenada. El "
               "código nuevo vive en el relleno y en <b>tres rutinas "
               "huérfanas</b> del cartucho, no se mueve ni un patrón, y <b>en un "
               "MSX de primera generación se juega como el original</b>.",
        ),
        datos=dict(
            en=lambda i: ("<b>164</b> bytes changed in <b>24</b> stretches "
                          "&middot; <b>292</b>-byte IPS &middot; sprites not "
                          "drawn per frame <b>66.7 &rarr; 1.7</b> &middot; no "
                          "ROM distributed"),
            es=lambda i: ("<b>164</b> bytes cambiados en <b>24</b> tramos "
                          "&middot; IPS de <b>292</b> bytes &middot; sprites "
                          "sin pintar por cuadro <b>66,7 &rarr; 1,7</b> "
                          "&middot; no se distribuye ninguna ROM"),
        ),
        nota=dict(
            en="tested in openMSX (MSX and Philips NMS 8250); not yet on real hardware",
            es="probado en openMSX (MSX y Philips NMS 8250); todavía no en una máquina real",
        ),
    ),
    dict(
        clave="mahjong-en",
        titulo="Konami&rsquo;s Mahjong Dojo &mdash; English patch",
        anio=1984,
        repo="https://github.com/antxiko/KonamisMahjongDojo-ENPatch",
        web="https://antxiko.github.io/KonamisMahjongDojo-ENPatch/",
        meta=dict(
            en="Konami &middot; MSX &middot; RC-707 &middot; IPS patch, unofficial",
            es="Konami &middot; MSX &middot; RC-707 &middot; parche IPS, extraoficial",
        ),
        claim=dict(
            en="The cartridge is in Japanese, and so is the screen that tells you "
               "why you won. This puts every screen you have to read into English "
               "<b>without changing one instruction of the game</b> &mdash; and "
               "gives it the tutorial it never had: <b>twenty attract screens</b> "
               "with all thirty-four tiles drawn, hooked on with a single "
               "<code>jp</code>. The room came from a gap the cartridge leaves "
               "inside its own tiles, and the centre of the screen writes "
               "<b>two letters per character cell</b> to fit.",
            es="El cartucho está en japonés, y la pantalla que dice por qué has "
               "ganado también. Esto pasa al inglés todas las pantallas que hay "
               "que leer <b>sin cambiar ni una instrucción del juego</b> &mdash;y "
               "de paso le pone el tutorial que nunca tuvo: <b>veinte pantallas</b> "
               "en el modo attract con las treinta y cuatro fichas dibujadas, "
               "enganchadas con un solo <code>jp</code>&mdash;. El sitio salió del "
               "hueco que el cartucho deja dentro de sus propias fichas, y el "
               "centro de la pantalla escribe <b>dos letras por celda</b> para que "
               "quepa.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(12103, i)} bytes changed in <b>46</b> blocks "
                          f"&middot; <b>0</b> outside them &middot; "
                          f"{cif(12511, i)}-byte IPS &middot; <b>20</b> tutorial "
                          f"screens &middot; no ROM distributed"),
            es=lambda i: (f"{cif(12103, i)} bytes cambiados en <b>46</b> bloques "
                          f"&middot; <b>0</b> fuera de ellos &middot; IPS de "
                          f"{cif(12511, i)} bytes &middot; <b>20</b> pantallas de "
                          f"tutorial &middot; no se distribuye ninguna ROM"),
        ),
        nota=dict(
            en="work in progress: playable, but not finished",
            es="trabajo en curso: se juega, pero no está terminado",
        ),
    ),
    dict(
        clave="majutsushi-tutorial",
        titulo="Hai no Majutsushi &mdash; English translation and tutorial",
        anio=1989,
        repo="https://github.com/antxiko/Majutsushi-TutorialPatch",
        web="https://antxiko.github.io/Majutsushi-TutorialPatch/",
        meta=dict(
            en="Konami &middot; MSX2 &middot; RC-765 &middot; IPS patch, unofficial",
            es="Konami &middot; MSX2 &middot; RC-765 &middot; parche IPS, extraoficial",
        ),
        claim=dict(
            en="A Japanese mahjong, now <b>in English</b>: the title logo, the attract "
               "introduction, every menu, the yaku and the scores, the call-outs and the "
               "numbers and winds on the tiles. The kanji font becomes pairs of Latin "
               "letters, the strings move and every pointer is corrected; the logo, the "
               "big MAHJONG over the jigsaw and the tile faces in their four sizes are "
               "drawn again within the cartridge&rsquo;s own tile budgets. And <b>F1</b> "
               "on the first menu opens <b>nine screens</b> that teach the game.",
            es="Un mahjong japonés, ahora <b>en inglés</b>: el logotipo del título, la "
               "presentación de la demo, todos los menús, los yaku y los puntos, los "
               "rótulos de las llamadas y los números y los vientos de las fichas. La "
               "fuente de kanji pasa a parejas de letras latinas, las cadenas cambian de "
               "sitio y se corrige cada puntero; el logotipo, el MAHJONG grande sobre el "
               "puzle y las caras de las fichas en sus cuatro tallas se dibujan de nuevo "
               "dentro de los tiles que ya tiene el cartucho. Y con <b>F1</b> en el primer "
               "menú, <b>nueve pantallas</b> enseñan a jugar.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(19652, i)} bytes changed &middot; "
                          f"{cif(22997, i)}-byte IPS &middot; <b>9</b> "
                          f"tutorial screens &middot; no ROM distributed"),
            es=lambda i: (f"{cif(19652, i)} bytes cambiados &middot; "
                          f"IPS de {cif(22997, i)} bytes &middot; <b>9</b> "
                          f"pantallas de tutorial &middot; no se distribuye ninguna ROM"),
        ),
        nota=dict(
            en="tested in openMSX; not yet on real hardware",
            es="probado en openMSX; todavía no en una máquina real",
        ),
    ),
    dict(
        clave="warinmiddleearth-patch",
        titulo="War in Middle Earth &mdash; Araubi&rsquo;s patch",
        anio=1989,
        repo="https://github.com/antxiko/WarinMiddleEarth-MSX-Patch",
        web="https://antxiko.github.io/WarinMiddleEarth-MSX-Patch/",
        meta=dict(
            en="Melbourne House / Dro Soft &middot; MSX &middot; tape &middot; "
               "IPS patch, unofficial",
            es="Melbourne House / Dro Soft &middot; MSX &middot; cinta &middot; "
               "parche IPS, extraoficial",
        ),
        claim=dict(
            en="Araubi asked for three things on the forum and six came out. The "
               "enemy was invisible because the loop that plants units on the map "
               "<b>stops one slot before the enemy side begins</b>; a unit&rsquo;s "
               "qualities were adjectives with no numbers; and the Ring&rsquo;s "
               "deadline &mdash;a countdown of months the game never shows&mdash; "
               "now sits beside the ring in the bearer&rsquo;s sheet. The enemy "
               "also got <b>the Eye of Sauron</b>, because a free bit in the map "
               "byte was all it took to tell the two sides apart. The new code "
               "lives inside the <b>ZX beeper engine this port brought across and "
               "never calls</b>. And the <b>whole map is repainted</b>: 122 of the "
               "128 tiles, drawn in a PNG and turned into patch entries by the "
               "tool itself.",
            es="Araubi pidió tres cosas en el foro y salieron seis. Las unidades "
               "enemigas no se veían porque el bucle que las siembra en el mapa "
               "<b>para una ranura antes de que empiece el bando enemigo</b>; las "
               "cualidades de una unidad eran adjetivos sin número; y el plazo del "
               "Anillo &mdash;una cuenta atrás de meses que el juego no enseña&mdash; "
               "sale ya al lado del anillo, en la ficha del portador. Las enemigas "
               "llevan además <b>el Ojo de Sauron</b>, porque bastaba un bit libre "
               "del byte de mapa para distinguir los dos bandos. El código nuevo "
               "vive dentro del <b>motor de altavoz del ZX que esta conversión "
               "trajo y no llama nadie</b>. Y el <b>mapa viene repintado entero</b>: "
               "122 de los 128 tiles, dibujados en un PNG y convertidos en entradas "
               "del parche por la propia herramienta.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(1396, i)} bytes changed in <b>130</b> "
                          "places &middot; <b>0</b> outside the table &middot; "
                          f"<b>0</b> shifted &middot; {cif(1718, i)}-byte IPS "
                          "&middot; no tape distributed"),
            es=lambda i: (f"{cif(1396, i)} bytes cambiados en <b>130</b> "
                          "sitios &middot; <b>0</b> fuera de la tabla &middot; "
                          f"<b>0</b> desplazados &middot; IPS de {cif(1718, i)} "
                          "bytes &middot; no se distribuye ninguna cinta"),
        ),
        nota=dict(
            en="playable; Araubi finished a game with the September build, nobody "
               "has with the map repainted",
            es="se juega; Araubi terminó una partida con la versión de septiembre, "
               "con el mapa repintado todavía nadie",
        ),
    ),
    dict(
        clave="twinbee-enhanced",
        titulo="Twin Bee Enhanced (MSX2)",
        anio=1986,
        repo="https://github.com/antxiko/TwinBee-Enhanced-MSX2-Patch",
        web="https://antxiko.github.io/TwinBee-Enhanced-MSX2-Patch/",
        meta=dict(
            en="Konami &middot; MSX &rarr; MSX2 + SCC &middot; RC-740 &middot; IPS patch, unofficial",
            es="Konami &middot; MSX &rarr; MSX2 + SCC &middot; RC-740 &middot; parche IPS, extraoficial",
        ),
        claim=dict(
            en="The 32 KB cartridge turned into an <b>MSX2</b> game: the scenery "
               "scrolls <b>a pixel at a time</b> on a Screen 5 bitmap, the five "
               "stages and their five bosses wear <b>Guantxip&rsquo;s graphics</b>, "
               "two sprites laid on top of each other give <b>three colours per "
               "line</b>, and the music plays on the <b>SCC</b>, as in the Konami "
               "Game Collection. F1 pauses the game with the scoreboard.",
            es="El cartucho de 32 KB convertido en un juego de <b>MSX2</b>: el "
               "decorado se desplaza <b>píxel a píxel</b> sobre un mapa de bits de "
               "Screen 5, las cinco fases y sus cinco jefes llevan <b>los gráficos "
               "de Guantxip</b>, dos sprites superpuestos dan <b>tres colores por "
               "línea</b> y la música suena por el <b>SCC</b>, como en la Konami "
               "Game Collection. F1 pausa el juego con el marcador.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(140977, i)}-byte IPS &middot; <b>5</b> stages and "
                          "<b>5</b> bosses redrawn &middot; <b>256 KB</b> MegaROM with "
                          "SCC &middot; no ROM distributed"),
            es=lambda i: (f"IPS de {cif(140977, i)} bytes &middot; <b>5</b> fases y "
                          "<b>5</b> jefes redibujados &middot; MegaROM de <b>256 KB</b> "
                          "con SCC &middot; no se distribuye ninguna ROM"),
        ),
        nota=dict(
            en="the whole game played in openMSX (C-BIOS and Sony HB-F900); not yet on real hardware",
            es="el juego entero jugado en openMSX (C-BIOS y Sony HB-F900); todavía no en una máquina real",
        ),
    ),
    dict(
        clave="pooyan-arcade",
        titulo="Pooyan with the arcade graphics (MSX2)",
        anio=1985,
        repo="https://github.com/antxiko/Pooyan-Arcade-MSX2-Patch",
        web="https://antxiko.github.io/Pooyan-Arcade-MSX2-Patch/",
        meta=dict(
            en="Konami / Hudson Soft &middot; MSX &rarr; MSX2 &middot; 16 KB cartridge &middot; IPS patch, unofficial",
            es="Konami / Hudson Soft &middot; MSX &rarr; MSX2 &middot; cartucho de 16 KB &middot; parche IPS, extraoficial",
        ),
        claim=dict(
            en="The MSX game, with its horizontal screen, its logic and its sounds, wearing the "
               "<b>graphics of Konami&rsquo;s 1982 arcade machine</b>: every sprite redrawn as "
               "<b>two sprites laid on top of each other, three colours per line</b>; the tree, "
               "the cliff and the bonus rebuilt from the arcade&rsquo;s own tiles on the MSX "
               "layout, with its logo, letters, basket, pulley and palette. And the arcade&rsquo;s "
               "<b>second bonus stage</b>, the strawberry one, now alternates with the MSX one.",
            es="El juego de MSX, con su pantalla horizontal, su lógica y sus sonidos, con "
               "<b>los gráficos de la recreativa de Konami de 1982</b>: cada sprite redibujado "
               "como <b>dos sprites superpuestos, tres colores por línea</b>; el árbol, el "
               "acantilado y el bonus montados con las casillas de la recreativa sobre la "
               "geometría del MSX, con su logotipo, letras, cesta, polea y paleta. Y el "
               "<b>segundo bonus</b> de la recreativa, el de las fresas, que ahora alterna con el del MSX.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(16291, i)}-byte IPS &middot; <b>32 KB</b> output &middot; "
                          "<b>64</b> sprite patterns &middot; no ROM or arcade file distributed"),
            es=lambda i: (f"IPS de {cif(16291, i)} bytes &middot; salida de <b>32 KB</b> &middot; "
                          "<b>64</b> patrones de sprite &middot; no se distribuye ninguna ROM ni fichero de la recreativa"),
        ),
        nota=dict(
            en="work in progress: playable in openMSX, not yet on real hardware",
            es="trabajo en curso: jugable en openMSX, todavía no en una máquina real",
        ),
    ),
]

# Las cuentas de la cabecera salen de la lista, no de escribirlas a mano: al
# anadir un proyecto se ponen al dia solas. Un proyecto lleva 'terminado=False'
# cuando no esta al 100 %, y 'web' a None cuando todavia no tiene sitio
# publicado. Ojo: 'nota' NO sirve para esto, porque la llevan tambien los
# terminados que tienen alguna pregunta abierta.
N_JUEGOS = len(DESENSAMBLADOS)
N_CINTAS = sum(1 for p in DESENSAMBLADOS if es_cinta(p))
N_DISCOS = sum(1 for p in DESENSAMBLADOS if es_disco(p))
N_CARTUCHOS = N_JUEGOS - N_CINTAS - N_DISCOS
N_TERMINADOS = sum(1 for p in DESENSAMBLADOS if p.get("terminado", True))
N_CON_WEB = sum(1 for p in DESENSAMBLADOS if p.get("web"))
ANIOS = "%d-%d" % (min(p["anio"] for p in DESENSAMBLADOS),
                   max(p["anio"] for p in DESENSAMBLADOS))

# Rotulo de cuenta de un grupo: '12 cartridges', '4 tapes' o, si hay de las dos
# clases, '3 games'. Sale de la lista, como las demas cuentas.
CUENTA = dict(
    en=dict(cinta=("tape", "tapes"), cartucho=("cartridge", "cartridges"), disco=("game", "games"),
            juego=("game", "games")),
    es=dict(cinta=("cinta", "cintas"), cartucho=("cartucho", "cartuchos"), disco=("juego", "juegos"),
            juego=("juego", "juegos")),
)


def cuenta(proyectos, idioma):
    n = len(proyectos)
    cintas = sum(1 for p in proyectos if es_cinta(p))
    discos = sum(1 for p in proyectos if es_disco(p))
    clase = ("cinta" if cintas == n else "disco" if discos == n
             else "cartucho" if cintas == discos == 0 else "juego")
    return f"{n} {CUENTA[idioma][clase][n != 1]}"


def html_cifras(idioma, t):
    return ('<div class="cifras">'
            + "".join(f'<div class="cifra"><b>{v}</b><span>{e}</span></div>'
                      for v, e in t["cifras"])
            + '</div>')


def html_metodo(idioma, t):
    return '<div class="n">' + "".join(f"<p>{x}</p>" for x in t["met"]) + '</div>'


# Las secciones de primer nivel. Una seccion lleva o bien solo 'proyectos' (una
# rejilla) o bien ademas 'partes': subsecciones con ancla y rotulo propio, cada
# una con sus 'proyectos' o con un 'html' (idioma, textos) -> html. La seccion
# gana entonces un menu propio para saltar entre partes.
HERRAMIENTAS = [
    dict(
        clave="serie-db",
        titulo="La base de datos de la serie",
        anio=2026,
        repo="https://github.com/antxiko/MSX-disassembly-database",
        web="https://antxiko.github.io/MSX-disassembly-database/",
        meta=dict(
            en="49 projects &middot; measured, not copied &middot; 28 tests",
            es="49 proyectos &middot; medido, no copiado &middot; 28 pruebas",
        ),
        claim=dict(
            en="What comes out of looking at all of them at once. Every figure "
               "here is <b>measured again</b> against the listings the "
               "repositories publish today, never copied from a README &mdash; "
               "and that alone found <b>four cards quoting a density their own "
               "listing no longer gives</b>. It also shows that the joystick "
               "read is <b>thirty-six identical bytes in eighteen cartridges "
               "going by twelve different names</b>, and that seventeen "
               "cartridges carry Konami&rsquo;s hidden mark, all seventeen "
               "matching the catalogue number their card publishes.",
            es="Lo que sale de mirarlos todos a la vez. Cada cifra está "
               "<b>medida otra vez</b> sobre los listados que los repositorios "
               "publican hoy, nunca copiada de un README &mdash;y sólo con eso "
               "aparecieron <b>cuatro fichas que publican una densidad que su "
               "propio listado ya no da</b>&mdash;. También enseña que la "
               "lectura de mandos son <b>treinta y seis bytes idénticos en "
               "dieciocho cartuchos con doce nombres distintos</b>, y que "
               "diecisiete cartuchos llevan la marca oculta de Konami, los "
               "diecisiete con el número de catálogo que publica su ficha.",
        ),
        datos=dict(
            en=lambda i: (f"{cif(249851, i)} instructions &middot; "
                          f"{cif(81234, i)} comments &middot; <b>32.5 %</b> "
                          f"across the series &middot; <b>0</b> routines below "
                          f"10 % &middot; {cif(1465115, i)} bytes of binary"),
            es=lambda i: (f"{cif(249851, i)} instrucciones &middot; "
                          f"{cif(81234, i)} comentarios &middot; <b>32,5 %</b> "
                          f"en toda la serie &middot; <b>0</b> rutinas por "
                          f"debajo del 10 % &middot; {cif(1465115, i)} bytes "
                          f"de binario"),
        ),
        nota=dict(en="", es=""),
    ),
]

# --------------------------------------------------------------------------
# Las utilidades, los juegos y MSXon: proyectos que no son de la serie. Sus
# frases salen del README de cada repositorio; ninguno tiene web propia, asi
# que la tarjeta lleva solo el enlace al repositorio.
def fijo(en, es):
    """'datos' de una tarjeta que no se calcula de ningun listado."""
    return dict(en=lambda i: en, es=lambda i: es)


SIN_NOTA = dict(en="", es="")

UTILIDADES = [
    dict(
        clave="npackr",
        titulo="nPackR",
        anio=2026,
        repo="https://github.com/antxiko/msx-yamanooto-npackr",
        web=None,
        meta=dict(
            en="Python + Z80, Rust GUI &middot; Yamanooto cartridge &middot; v1.7.5",
            es="Python + Z80, GUI en Rust &middot; cartucho Yamanooto &middot; v1.7.5",
        ),
        claim=dict(
            en="Builds the image for a <b>Yamanooto cartridge</b> out of your own "
               "ROMs: a menu on the cartridge and the games behind it. It tells "
               "each game&rsquo;s mapper by its SHA1, converts the ASCII8/ASCII16 "
               "ones, and patches Metal Gear, Metal Gear 2 and The Maze of Galious "
               "(also the Enhanced) on the fly so they <b>save the game to the cartridge&rsquo;s "
               "flash</b>.",
            es="Monta la imagen para un <b>cartucho Yamanooto</b> con tus propias "
               "ROMs: un menú en el cartucho y los juegos detrás. Reconoce el "
               "mapper de cada juego por su SHA1, convierte los ASCII8/ASCII16 y "
               "parchea al vuelo Metal Gear, Metal Gear 2 y The Maze of Galious "
               "(también el Enhanced) para que <b>graben la partida en la flash del cartucho</b>.",
        ),
        datos=fijo("GUI for <b>Windows, Linux and macOS</b> &middot; also from the command line",
                   "GUI para <b>Windows, Linux y macOS</b> &middot; también por línea de órdenes"),
        nota=SIN_NOTA,
    ),
    dict(
        clave="openmsxnet",
        titulo="openMSXnet",
        anio=2026,
        repo="https://github.com/antxiko/openMSXnet",
        web=None,
        meta=dict(
            en="C++ + Z80 &middot; openMSX &middot; UNAPI TCP/IP 1.1",
            es="C++ + Z80 &middot; openMSX &middot; UNAPI TCP/IP 1.1",
        ),
        claim=dict(
            en="Real TCP/IP networking for MSX software running in openMSX: a "
               "device inside the emulator that uses the host computer&rsquo;s "
               "network, and a TSR on the MSX offering the standard UNAPI "
               "interface. hget, telnet or sntp run unmodified. <b>It is now part "
               "of openMSX</b>: the device was merged into the official emulator.",
            es="Red TCP/IP de verdad para el software de MSX que corre en openMSX: "
               "un dispositivo dentro del emulador que usa la red del ordenador y "
               "un TSR en el MSX con la interfaz UNAPI estándar. hget, telnet o "
               "sntp funcionan sin tocarlos. <b>Ya forma parte de openMSX</b>: el "
               "dispositivo se integró en el emulador oficial.",
        ),
        datos=fijo("DNS &middot; up to <b>4</b> TCP connections and <b>4</b> UDP",
                   "DNS &middot; hasta <b>4</b> conexiones TCP y <b>4</b> UDP"),
        nota=dict(en="merged into openMSX, PR #2147, 2026-08-10",
                  es="integrado en openMSX, PR #2147, 10-08-2026"),
    ),
    dict(
        clave="msx-net-transfer",
        titulo="msx-net-transfer",
        anio=2026,
        repo="https://github.com/antxiko/msx-net-transfer",
        web=None,
        meta=dict(
            en="Rust (PC) + C (MSX) &middot; MSX-DOS 2 with UNAPI TCP/IP",
            es="Rust (PC) + C (MSX) &middot; MSX-DOS 2 con UNAPI TCP/IP",
        ),
        claim=dict(
            en="Moves files between the PC and a real MSX over the network, both "
               "ways and also from MSX to MSX. Everything speaks plain HTTP/1.0, so "
               "the same folder can be browsed from a web browser. The MSX finds "
               "the servers on the local network by itself, <b>without typing an "
               "IP</b>.",
            es="Pasa ficheros entre el PC y un MSX real por la red, en los dos "
               "sentidos y también de MSX a MSX. Todo habla HTTP/1.0 normal, así "
               "que la misma carpeta se ve desde un navegador. El MSX encuentra "
               "solo los servidores de la red local, <b>sin teclear la IP</b>.",
        ),
        datos=fijo("server for <b>Windows, Linux and macOS</b> &middot; NT.COM client of about <b>8.5 KB</b>",
                   "servidor para <b>Windows, Linux y macOS</b> &middot; cliente NT.COM de unos <b>8,5 KB</b>"),
        nota=SIN_NOTA,
    ),
    dict(
        clave="mhexditor",
        titulo="mHEXditor",
        anio=2026,
        repo="https://github.com/antxiko/mHEXditor",
        web=None,
        meta=dict(
            en="C (MSXgl + SDCC) &middot; MSX2 &middot; MSX-DOS 2 / Nextor",
            es="C (MSXgl + SDCC) &middot; MSX2 &middot; MSX-DOS 2 / Nextor",
        ),
        claim=dict(
            en="Hex editor and viewer for the MSX2, in 80 columns. It opens any "
               "file on the disk, shows it in hex and ASCII, searches for hex "
               "strings and edits bytes; it saves to a new copy unless you confirm "
               "you want the original overwritten. Only a window of the file is "
               "kept in RAM, so it opens files of <b>up to 720 KB</b>.",
            es="Editor y visor hexadecimal para MSX2 en 80 columnas. Abre cualquier "
               "fichero del disco, lo enseña en hex y ASCII, busca cadenas hex y "
               "edita bytes; graba en una copia nueva salvo que confirmes que "
               "quieres sobrescribir el original. Solo tiene en RAM un trozo del "
               "fichero, así que abre ficheros de <b>hasta 720 KB</b>.",
        ),
        datos=fijo("MHEXED.COM of about <b>10 KB</b> &middot; tested in openMSX",
                   "MHEXED.COM de unos <b>10 KB</b> &middot; probado en openMSX"),
        nota=SIN_NOTA,
    ),
    dict(
        clave="msxjuaneditor",
        titulo="MSXJuanEditor",
        anio=2026,
        repo="https://github.com/antxiko/MSXJuanEditor",
        web=None,
        meta=dict(
            en="Rust + Tauri &middot; Windows &middot; MSX SCREEN 2",
            es="Rust + Tauri &middot; Windows &middot; SCREEN 2 de MSX",
        ),
        claim=dict(
            en="Graphics editor for the MSX: tiles, 32&times;24 maps and 8&times;8 "
               "and 16&times;16 sprites, with the <b>TMS9918A&rsquo;s limits checked "
               "while you draw</b> (two colours per tile row, one colour per "
               "sprite). It imports a picture and cuts it into tiles, and exports "
               "to JSON, to C arrays for MSXgl and to binary.",
            es="Editor de gráficos de MSX: tiles, mapas de 32&times;24 y sprites de "
               "8&times;8 y 16&times;16, con <b>las limitaciones del TMS9918A "
               "comprobadas mientras dibujas</b> (dos colores por fila de tile, un "
               "color por sprite). Importa una imagen y la trocea en tiles; exporta "
               "a JSON, a arrays de C para MSXgl y a binario.",
        ),
        datos=fijo("portable executable of about <b>8 MB</b>",
                   "ejecutable portable de unos <b>8 MB</b>"),
        nota=SIN_NOTA,
    ),
    dict(
        clave="roomsniffer",
        titulo="RoOmSniFfeR",
        anio=2026,
        repo="https://github.com/antxiko/RoOmSniFfeR",
        web=None,
        meta=dict(
            en="Python &middot; Telegram bot",
            es="Python &middot; bot de Telegram",
        ),
        claim=dict(
            en="Searches for ROMs on archive.org, the Internet Archive and "
               "CDRomance, and returns the link to the actual file. When the game "
               "sits inside a TOSEC pack in a single .zip, it <b>looks inside the "
               "zip</b> and links the game, without downloading the whole pack.",
            es="Busca ROMs en archive.org, el Internet Archive y CDRomance, y "
               "devuelve el enlace al archivo concreto. Si el juego está dentro de "
               "un pack TOSEC en un solo .zip, <b>mira dentro del zip</b> y da el "
               "enlace al juego, sin bajarse el pack entero.",
        ),
        datos=fijo("<b>120+</b> systems &middot; inline mode too",
                   "más de <b>120</b> sistemas &middot; también en modo inline"),
        nota=SIN_NOTA,
    ),
    dict(
        clave="morse328p",
        titulo="MORSE328p",
        anio=2022,
        repo="https://github.com/antxiko/MORSE328p",
        web=None,
        meta=dict(
            en="C++ (Arduino) &middot; ATmega328p",
            es="C++ (Arduino) &middot; ATmega328p",
        ),
        claim=dict(
            en="Plays in Morse code the text that reaches an ATmega328p &mdash; the "
               "microcontroller of the Arduino Uno &mdash; through its serial port.",
            es="Toca en morse el texto que le llega por el puerto serie a un "
               "ATmega328p, el microcontrolador del Arduino Uno.",
        ),
        datos=fijo("tested on Arduino Uno, Leonardo, a breadboard 328p and an ATtiny85",
                   "probado en Arduino Uno, Leonardo, un 328p en protoboard y un ATtiny85"),
        nota=SIN_NOTA,
    ),
]

JUEGOS = [
    dict(
        clave="tinytetrisvs",
        titulo="Tiny Tetris VS",
        anio=2026,
        repo="https://github.com/antxiko/TinyTetrisVS",
        web=None,
        meta=dict(
            en="C &middot; MSX &middot; 32 KB cartridge &middot; 4 players",
            es="C &middot; MSX &middot; cartucho de 32 KB &middot; 4 jugadores",
        ),
        claim=dict(
            en="Battle Tetris for four on an MSX: four boards on one screen, and "
               "every line you clear sends garbage to the opponent you are aiming "
               "at; T-spins and combos send more. With the <b>Ninja Tap</b> four "
               "people play; if players are missing, the computer fills the gaps.",
            es="Tetris de combate para cuatro en un MSX: cuatro tableros en una "
               "pantalla, y cada línea que haces manda basura al rival que tengas "
               "apuntado; los T-spins y los combos mandan más. Con el <b>Ninja "
               "Tap</b> juegan cuatro personas; si falta gente, la máquina ocupa "
               "los huecos.",
        ),
        datos=fijo("MSX with <b>16 KB</b> of RAM &middot; Ninja Tap optional",
                   "MSX con <b>16 KB</b> de RAM &middot; Ninja Tap opcional"),
        nota=SIN_NOTA,
    ),
    dict(
        clave="tetrisgg",
        titulo="Tetris GG",
        anio=2026,
        repo="https://github.com/antxiko/TetrisGG",
        web=None,
        meta=dict(
            en="C (devkitSMS + SDCC) &middot; Sega Game Gear",
            es="C (devkitSMS + SDCC) &middot; Sega Game Gear",
        ),
        claim=dict(
            en="Tetris for the Game Gear, <b>in colour</b>: seven pieces with "
               "rotation and wall kick, a ghost piece, levels that speed up every "
               "10 lines, and the Underwater theme from Alex Kidd in Miracle World. "
               "Playable from start to finish.",
            es="Tetris para Game Gear, <b>en color</b>: siete piezas con rotación y "
               "wall-kick, pieza fantasma, niveles que aceleran cada 10 líneas y la "
               "música Underwater de Alex Kidd in Miracle World. Jugable de "
               "principio a fin.",
        ),
        datos=fijo("still to come: sound effects and high scores in SRAM",
                   "pendiente: efectos de sonido y récords en SRAM"),
        nota=SIN_NOTA,
    ),
    dict(
        clave="ocfs",
        titulo="OpenComputerFutbolSimulator",
        anio=2026,
        repo="https://github.com/antxiko/OpenComputerFutbolSimulator",
        web=None,
        meta=dict(
            en="Godot 4.6.2 / GDScript &middot; PC",
            es="Godot 4.6.2 / GDScript &middot; PC",
        ),
        claim=dict(
            en="A simulator of the Spanish league: you run a club (tactics, "
               "line-ups, transfers, youth academy) and the computer plays the rest "
               "for <b>20 seasons</b>, with the first and second divisions, the "
               "Copa, the Supercopa and the Champions League. Matches can be "
               "watched in a 2D viewer.",
            es="Simulador de la Liga española: llevas un club (tácticas, "
               "alineaciones, fichajes, cantera) y la máquina juega el resto "
               "durante <b>20 temporadas</b>, con Primera y Segunda, Copa, "
               "Supercopa y Champions. Los partidos se pueden ver en un visor 2D.",
        ),
        datos=fijo("v0.1.0, the first release playable end to end &middot; no team or player data distributed",
                   "v0.1.0, primer release jugable de principio a fin &middot; no distribuye datos de equipos ni jugadores"),
        nota=SIN_NOTA,
    ),
    dict(
        clave="mysticbbsgames",
        titulo="MysticBBSGames",
        anio=2026,
        repo="https://github.com/antxiko/MysticBBSGames",
        web=None,
        meta=dict(
            en="Python &middot; doors for Mystic BBS",
            es="Python &middot; doors para Mystic BBS",
        ),
        claim=dict(
            en="<b>Twenty</b> text-mode games for a BBS: Dope Wars, Wordle, "
               "Minesweeper, Snake, a roguelike&hellip; Each one is a single Python "
               "file using only the standard library, in 80&times;24 with CP437 "
               "characters and ANSI colours, and they share an online high-score "
               "table across BBSes.",
            es="<b>Veinte</b> juegos en modo texto para una BBS: Dope Wars, Wordle, "
               "Buscaminas, Snake, un roguelike&hellip; Cada uno es un solo fichero "
               "de Python con la biblioteca estándar, en 80&times;24 con caracteres "
               "CP437 y colores ANSI, y comparten una tabla de récords online entre "
               "BBS.",
        ),
        datos=fijo("also playable in any ANSI terminal &middot; demo on No Signal BBS",
                   "también en cualquier terminal ANSI &middot; demo en No Signal BBS"),
        nota=SIN_NOTA,
    ),
]

MSXON = [
    dict(
        clave="msxon",
        titulo="MSXon",
        anio=2026,
        repo="https://github.com/antxiko/MSXon",
        web=None,
        meta=dict(
            en="C (MSX) + Node.js (server) &middot; MSX2 &middot; v0.12",
            es="C (MSX) + Node.js (servidor) &middot; MSX2 &middot; v0.12",
        ),
        claim=dict(
            en="Online multiplayer games for <b>real MSX2 computers</b>. A lobby on "
               "the MSX leads to the games: draughts, parchís, Texas Hold&rsquo;em, "
               "four-player Tetris, Bomberman, Frog &amp; Flies and Burdyn, an RPG "
               "for up to 14 players. Where it is needed, the server is the "
               "referee: in poker it is the server that shuffles and deals.",
            es="Juegos online multijugador para <b>MSX2 reales</b>. Un lobby en el "
               "MSX da paso a los juegos: damas, parchís, Texas Hold&rsquo;em, "
               "Tetris a cuatro, Bomberman, Frog &amp; Flies y Burdyn, un RPG para "
               "hasta 14 jugadores. Donde hace falta, el servidor hace de árbitro: "
               "en el póker es él quien baraja y reparte.",
        ),
        datos=fijo("tested on real hardware with ObsoNET, GR8NET, BadCat and ESP-01",
                   "probado en hardware real con ObsoNET, GR8NET, BadCat y ESP-01"),
        nota=SIN_NOTA,
    ),
]


# LAS NOVEDADES: de aqui salen los dos feeds Atom (feed.xml y es/feed.xml). Una
# entrada por publicacion, la mas nueva ARRIBA, escrita a mano en el mismo
# commit que pone el proyecto en la portada. Reglas:
#   - 'id' no se toca NUNCA despues de publicarlo: es la identidad de la
#     entrada para el lector; si cambia, todos los lectores la ensenan otra vez
#     como nueva. Y no se reutiliza para otra noticia.
#   - 'fecha' en RFC 3339 con huso explicito (2026-09-09T18:00:00+02:00). Nada
#     de horas locales sin huso ni de strftime con nombres de mes. Las de abajo
#     estan MEDIDAS, no inventadas: el primer commit que anadio docs/index.html
#     en el repositorio de cada proyecto; y en los dos parches, que heredan el
#     historial del desensamblado del que se clonaron, el commit de esta portada
#     que los puso en ella.
#   - 'clave' es el proyecto del que habla; su web es el enlace de la entrada
#     (o 'enlace', si se da).
#   - 'otras' (opcional): mas proyectos de los que habla la misma entrada,
#     cuando se publican juntos (los tres parches del Yamanooto).
#   - 'clase': "nuevo" (el proyecto se publica) o "actualiza" (algo nuevo en
#     uno ya publicado).
#   - 'titulo' y 'resumen' son opcionales, bilingues y en TEXTO PLANO. Sin
#     ellos, el titulo sale del nombre del proyecto y de su clase, y el resumen
#     de la linea de cifras de su tarjeta, que asi no se copia dos veces.
# El build para si un id se repite, una fecha no es RFC 3339, el orden no es de
# nueva a vieja, una clave no existe o un proyecto se queda sin novedad.
# --------------------------------------------------------------------------
NOVEDADES = [
    dict(id="holeinoneext-publicado", clave="holeinoneext",
         clase="nuevo", fecha="2026-12-24T01:31:08+01:00",
         enlace="https://antxiko.github.io/HoleInOneExtensionCourse-disassembly/",
         titulo=dict(en="Hole in One Extension Course, taken apart: draw your own golf course",
                     es="Hole in One Extension Course, desmontado: dibuja tu propio campo de golf"),
         resumen=dict(
             en="HAL Laboratory's 1985 tape for the Hole in One cartridge, both sides rebuilt byte for byte. How the course editor "
                "works, with a hole drawn, tried, saved and played on the cartridge, and the 54 holes of its three courses. And its "
                "secrets: a hole with HAL spelled out in trees, another shaped like a skull, and an instruction missing from the "
                "courses you save, which can reset the MSX when you load them.",
             es="La cinta de HAL Laboratory de 1985 para el cartucho Hole in One, con las dos caras rehechas byte a byte. Cómo se "
                "maneja el editor de campos, con un hoyo dibujado, probado, grabado y jugado en el cartucho, y los 54 hoyos de sus tres "
                "campos. Y sus secretos: un hoyo con HAL escrito con árboles, otro con forma de calavera, y una instrucción que "
                "falta en los campos que grabas y puede reiniciar el MSX al cargarlos.")),
    dict(id="tetsuman-publicado", clave="tetsuman",
         clase="nuevo", fecha="2026-12-24T01:24:28+01:00",
         enlace="https://antxiko.github.io/Tetsuman-disassembly/",
         titulo=dict(en="Tetsuman, taken apart: when an opponent slips up, you pay",
                     es="Tetsuman, desmontado: cuando falla un contrario, pagas tú"),
         resumen=dict(
             en="HAL Laboratory's 1985 mahjong for the MSX, 16 KB rebuilt byte for byte and commented to 51.8%, in both of its "
                "versions. All 37 scoring hands are here, scored by the cartridge itself. And its secrets: the penalty for an "
                "opponent's false win lands on you, the nine gates open in one suit only, kokushi musou does not exist in one of the "
                "versions because it reads the wrong address, and a hundred fu show up as -0.",
             es="El mahjong de HAL Laboratory de 1985 para MSX, 16 KB rehechos byte a byte y comentados al 51,8 %, en sus dos "
                "versiones. Están las 37 jugadas, puntuadas por el propio cartucho. Y sus secretos: el castigo por la mano en falso de "
                "un contrario lo pagas tú, las nueve puertas solo se abren en un palo, kokushi musou no existe en una de las versiones "
                "porque lee la dirección que no es, y cien fu salen como -0.")),
    dict(id="rollerball-publicado", clave="rollerball",
         clase="nuevo", fecha="2026-12-24T00:37:22+01:00",
         enlace="https://antxiko.github.io/RollerBall-disassembly/",
         titulo=dict(en="Roller Ball, taken apart: a pinball that breaks itself if you copy it",
                     es="Roller Ball, desmontado: un pinball que se estropea si lo copias"),
         resumen=dict(
             en="HAL Laboratory's 1984 pinball for the MSX, 16 KB rebuilt byte for byte and commented to 47.8%. The four-screen "
                "table drawn from the ROM, every target with its points and its GIF, and the physics of the ball reproduced step by "
                "step. And its secrets: a trap that spoils the program if it is copied to RAM, two bugs in the bounces and a key "
                "that silences the demo.",
             es="El pinball de HAL Laboratory de 1984 para MSX, 16 KB rehechos byte a byte y comentados al 47,8 %. La mesa de "
                "cuatro pantallas dibujada desde la ROM, cada diana con sus puntos y su GIF, y la física de la bola reproducida paso "
                "a paso. Y sus secretos: una trampa que estropea el programa si se copia a RAM, dos fallos en los rebotes y una tecla "
                "que calla la demostración.")),
    dict(id="mrchin-publicado", clave="mrchin",
         clase="nuevo", fecha="2026-12-23T23:55:03+01:00",
         enlace="https://antxiko.github.io/MrChin-disassembly/",
         titulo=dict(en="Mr. Chin, taken apart: why it pays to let a plate fall",
                     es="Mr. Chin, desmontado: por qué compensa dejar caer un plato"),
         resumen=dict(
             en="HAL Laboratory's 1984 game for the MSX, 8 KB rebuilt byte for byte and commented to 53.9%. How long each plate lasts, "
                "how a pole grows up to the next floor, the nine rounds and eleven sounds. A plate that falls and is caught is worth "
                "300 points, and with two players the controls depend on what the first button press came from.",
             es="El juego de HAL Laboratory de 1984 para MSX, 8 KB rehechos byte a byte y comentados al 53,9 %. Cuánto aguanta cada "
                "plato, cómo crece un poste hasta el piso siguiente, las nueve rondas y once sonidos. Un plato que se cae y se caza vale "
                "300 puntos, y con dos jugadores los mandos dependen de con qué se dio el primer disparo.")),
    dict(id="spacetrouble-publicado", clave="spacetrouble",
         clase="nuevo", fecha="2026-12-23T23:50:48+01:00",
         enlace="https://antxiko.github.io/SpaceTrouble-disassembly/",
         titulo=dict(en="Space Trouble, taken apart: a ship with barely enough energy",
                     es="Space Trouble, desmontado: una nave con la energía justa"),
         resumen=dict(
             en="HAL Laboratory's 1984 game for the MSX, 8 KB rebuilt byte for byte and commented to 56.5%. The five stages, the "
                "eight enemies with their paths drawn from the ROM, the twelve sounds and a whole round played. And its secrets: "
                "losing the ship at the station takes you to the next round, the distance flown is paid several times, and the "
                "program starts in the middle of the cartridge header.",
             es="El juego de HAL Laboratory de 1984 para MSX, 8 KB rehechos byte a byte y comentados al 56,5 %. Los cinco tramos, los "
                "ocho enemigos con sus caminos dibujados desde la ROM, los doce sonidos y una ronda entera jugada. Y sus secretos: "
                "perder la nave en la estación te pasa de ronda, lo volado se cobra varias veces, y el programa empieza en medio de "
                "la cabecera del cartucho.")),
    dict(id="oyoidetango-publicado", clave="oyoidetango",
         clase="nuevo", fecha="2026-12-23T23:50:29+01:00",
         enlace="https://antxiko.github.io/OyoideTango-disassembly/",
         titulo=dict(en="Oyoide Tango, taken apart: a crocodile that eats English words",
                     es="Oyoide Tango, desmontado: un cocodrilo que come palabras en inglés"),
         resumen=dict(
             en="HAL Laboratory's 1984 game for the MSX, 8 KB rebuilt byte for byte and commented to 52.8%. Its whole "
                "vocabulary is here, 161 words in thirteen subjects, in English and Japanese, with the exact rules. And its secrets: "
                "it takes its letters from the BIOS, so it can only be played on a Japanese MSX; it accepts a trackball without saying "
                "so; and it hides the crocodile with a trick of the video chip.",
             es="El juego de HAL Laboratory de 1984 para MSX, 8 KB rehechos byte a byte y comentados al 52,8 %. Está todo su "
                "vocabulario, 161 palabras en trece temas, en inglés, japonés y castellano, con las reglas exactas. Y sus secretos: "
                "coge las letras de la BIOS, así que solo se puede jugar en un MSX japonés; admite una bola sin decirlo; y esconde al "
                "cocodrilo con un truco del chip de vídeo.")),
    dict(id="karamaru-publicado", clave="karamaru",
         clase="nuevo", fecha="2026-12-23T23:03:40+01:00",
         enlace="https://antxiko.github.io/KaramaruChindouchuu-disassembly/",
         titulo=dict(en="Karamaru Chindou-chuu, taken apart: 47 prefectures by crow",
                     es="Karamaru Chindou-chuu, desmontado: 47 provincias a vuelo de cuervo"),
         resumen=dict(
             en="HAL Laboratory's 1984 game for the MSX, 16 KB rebuilt byte for byte and commented to 53.7%. A crow visits the "
                "47 prefectures of Japan, and you have to know where they are. All 47 landing screens are here, with their Japanese "
                "texts read and translated, and the BASIC program that draws the map. And its secrets: a visit that counts twice, a "
                "voice that does not know how to end, and a line that makes no sense on a European MSX.",
             es="El juego de HAL Laboratory de 1984 para MSX, 16 KB rehechos byte a byte y comentados al 53,7 %. Un cuervo visita las "
                "47 provincias de Japón, y hay que saber dónde están. Aquí van las 47 pantallas de llegada, con sus textos en japonés "
                "leídos y traducidos, y el programa en BASIC que dibuja el mapa. Y sus secretos: una visita que cuenta dos veces, una "
                "voz que no sabe acabar, y una línea que en un MSX europeo no se entiende.")),
    dict(id="balance-publicado", clave="balance",
         clase="nuevo", fecha="2026-12-23T22:41:37+01:00",
         enlace="https://antxiko.github.io/Balance-disassembly/",
         titulo=dict(en="Balance, taken apart: two versions, and one fails its own test",
                     es="Balance, desmontado: dos versiones, y una no pasa su propia prueba"),
         resumen=dict(
             en="HAL Laboratory's 1984 game for the MSX, 8 KB rebuilt byte for byte and commented to 52.1%. Both known versions are "
                "here, compared instruction by instruction: one adds itself up when switched on, gets it wrong and beeps ten times; the "
                "other drops the train straight through the scale. And the ten rounds drawn whole, the sums, and the digit that is "
                "always there.",
             es="El juego de HAL Laboratory de 1984 para MSX, 8 KB rehechos byte a byte y comentados al 52,1 %. Están las dos "
                "versiones que se conocen, comparadas instrucción a instrucción: una se suma a sí misma al encenderla, no le sale y pita "
                "diez veces; la otra deja caer el tren atravesando la balanza. Y las diez rondas enteras, las cuentas, y la cifra que "
                "siempre está ahí.")),
    dict(id="cuestar-publicado", clave="cuestar",
         clase="nuevo", fecha="2026-12-23T22:02:48+01:00",
         enlace="https://antxiko.github.io/CueStar-disassembly/",
         titulo=dict(en="Cue Star, taken apart: why it does not work on an MSX2",
                     es="Cue Star, desmontado: por qué no funciona en un MSX2"),
         resumen=dict(
             en="HAL Laboratory's 1984 game for the MSX, 8 KB rebuilt byte for byte and commented to 54.4%. A game of pairs with 40 "
                "kanji and their readings, all of them translated, and nine sounds. It calls a BIOS routine by its address instead of "
                "by its official entry, and that address moved on the MSX2; and it takes its hiragana from the computer, so it needs a "
                "Japanese one.",
             es="El juego de HAL Laboratory de 1984 para MSX, 8 KB rehechos byte a byte y comentados al 54,4 %. Un juego de parejas con "
                "40 kanji y sus lecturas, todos traducidos, y nueve sonidos. Llama a una rutina de la BIOS por su dirección y no por su "
                "entrada oficial, y en el MSX2 esa dirección cambió; y saca el hiragana del ordenador, así que hace falta uno japonés.")),
    dict(id="stepup-publicado", clave="stepup",
         clase="nuevo", fecha="2026-12-23T21:32:30+01:00",
         enlace="https://antxiko.github.io/StepUp-disassembly/",
         titulo=dict(en="Step Up, taken apart: a ten-storey building in 13 bytes",
                     es="Step Up, desmontado: un edificio de diez pisos en 13 bytes"),
         resumen=dict(
             en="The 1983 game for the MSX, 8 KB rebuilt byte for byte and commented to 51.7%. The eleven buildings drawn whole from the "
                "ROM, every enemy moving and its twelve sounds. And what nobody tells you: you have to jump to the saucer, being "
                "invincible is no use against cobwebs or holes, and at 500,000 points a two-letter code comes up.",
             es="El juego de 1983 para MSX, 8 KB rehechos byte a byte y comentados al 51,7 %. Los once edificios dibujados enteros desde "
                "la ROM, todos los enemigos en movimiento y sus doce sonidos. Y lo que no dice nadie: a la nave hay que saltar, ser "
                "invencible no sirve contra las telarañas ni los agujeros, y a los 500.000 puntos sale un código de dos letras.")),
    dict(id="supersnake-publicado", clave="supersnake",
         clase="nuevo", fecha="2026-12-23T21:26:14+01:00",
         enlace="https://antxiko.github.io/SuperSnake-disassembly/",
         titulo=dict(en="Super Snake, taken apart: the skull can be seen coming",
                     es="Super Snake, desmontado: la calavera se puede ver venir"),
         resumen=dict(
             en="HAL Laboratory's 1983 game for the MSX, 8 KB rebuilt byte for byte and commented to 55.2%. The exact rules, everything "
                "the snake can eat and its nine sounds. And its secrets: the skull always comes at the same count, the boxes move aside "
                "when you head for them, and the random numbers are bytes of the MSX's own ROM.",
             es="El juego de HAL Laboratory de 1983 para MSX, 8 KB rehechos byte a byte y comentados al 55,2 %. Las reglas exactas, todo lo "
                "que se come la serpiente y sus nueve sonidos. Y sus secretos: la calavera sale siempre a la misma cuenta, las cajas se "
                "apartan cuando se va derecho a por ellas, y los números al azar son bytes de la ROM del propio MSX.")),
    dict(id="superbilliards-publicado", clave="superbilliards",
         clase="nuevo", fecha="2026-12-23T21:11:33+01:00",
         enlace="https://antxiko.github.io/SuperBilliards-disassembly/",
         titulo=dict(en="Super Billiards, taken apart: a cartridge written in BASIC",
                     es="Super Billiards, desmontado: un cartucho escrito en BASIC"),
         resumen=dict(
             en="HAL Laboratory's 1983 game for the MSX, 8 KB rebuilt byte for byte and commented to 54.2%. It is a "
                "BASIC program with fourteen new commands in machine code: here it is whole, line by line, with the physics of the "
                "balls reproduced frame by frame. And its secrets: a number that restarts the computer, a bonus that falls short, a "
                "trackball it never mentions, and S.Iwata among the three names in the demo.",
             es="El juego de HAL Laboratory de 1983 para MSX, 8 KB rehechos byte a byte y comentados al 54,2 %. Es un "
                "programa en BASIC con catorce órdenes nuevas en código máquina: aquí está entero, línea a línea, con la física de "
                "las bolas reproducida cuadro a cuadro. Y sus secretos: un número que reinicia el ordenador, un premio que se queda a "
                "medias, un trackball del que no dice nada, y S.Iwata entre los tres nombres de la demostración.")),
    dict(id="heavyboxing-publicado", clave="heavyboxing",
         clase="nuevo", fecha="2026-12-23T20:29:21+01:00",
         enlace="https://antxiko.github.io/HeavyBoxing-disassembly/",
         titulo=dict(en="Heavy Boxing, taken apart: the difficulty is in the menu arrow",
                     es="Heavy Boxing, desmontado: la dificultad está en la flecha del menú"),
         resumen=dict(
             en="HAL Laboratory's 1983 boxing game for the MSX, 8 KB rebuilt byte for byte and commented to 55.6%. The exact rules, "
                "every pose of the two boxers and its five sounds. And its secrets: moving the menu arrow draws one of three "
                "rivals, the more tired a boxer is the more he lands, and a lead of 80 punches or more can lose the fight.",
             es="El juego de boxeo de HAL Laboratory de 1983 para MSX, 8 KB rehechos byte a byte y comentados al 55,6 %. Las reglas "
                "exactas, todas las posturas de los dos boxeadores y sus cinco sonidos. Y sus secretos: mover la flecha del menú "
                "sortea uno de tres rivales, cuanto más cansado está uno más acierta, y sacar 80 golpes o más puede hacer perder "
                "el combate.")),
    dict(id="picturepuzzle-publicado", clave="picturepuzzle",
         clase="nuevo", fecha="2026-12-23T20:23:38+01:00",
         enlace="https://antxiko.github.io/PicturePuzzle-disassembly/",
         titulo=dict(en="Picture Puzzle, taken apart: how to solve it in one move",
                     es="Picture Puzzle, desmontado: cómo resolverlo en un movimiento"),
         resumen=dict(
             en="HAL Laboratory's 1983 game for the MSX, 8 KB rebuilt byte for byte and commented to 50.3%. The six pictures, drawn "
                "from the ROM, its three tunes and how a sliding puzzle works when the only record of the board is the screen "
                "itself. And its secrets: hold the button and only one piece gets out of place, a game that ends on the hour "
                "without a word, and a horse with blue dots.",
             es="El juego de HAL Laboratory de 1983 para MSX, 8 KB rehechos byte a byte y comentados al 50,3 %. Los seis cuadros, "
                "dibujados desde la ROM, sus tres músicas y cómo funciona un rompecabezas que no apunta el tablero en ningún sitio "
                "más que en la pantalla. Y sus secretos: con el botón apretado solo se descoloca una pieza, la partida se acaba a "
                "la hora justa sin decir nada, y hay un caballo con puntos azules.")),
    dict(id="spacemazeattack-publicado", clave="spacemazeattack",
         clase="nuevo", fecha="2026-12-23T20:18:07+01:00",
         enlace="https://antxiko.github.io/SpaceMazeAttack-disassembly/",
         titulo=dict(en="Space Maze Attack, taken apart: sixteen maps and a hidden signature",
                     es="Space Maze Attack, desmontado: dieciséis mapas y una firma escondida"),
         resumen=dict(
             en="HAL Laboratory's 1983 game for the MSX, 8 KB rebuilt byte for byte and commented to 50.2%. The sixteen "
                "mazes with their shortest route, every figure, its sounds and how it scrolls four pixels at a time on an MSX. And "
                "its secrets: the author's signature with the date in the cartridge header, a shield that can be picked up with a "
                "shot, an extra ship that never comes at 100,000 points, and a trackball it never mentions.",
             es="El juego de HAL Laboratory de 1983 para MSX, 8 KB rehechos byte a byte y comentados al 50,2 %. Los dieciséis "
                "laberintos con su camino más corto, todas las figuras, sus sonidos y cómo mueve la pantalla de cuatro en cuatro "
                "puntos en un MSX. Y sus secretos: la firma del autor con la fecha en la cabecera del cartucho, un escudo que se "
                "coge de un disparo, una nave extra que no llega a los 100.000 puntos y una bola de la que no dice nada.")),
    dict(id="fruitsearch-publicado", clave="fruitsearch",
         clase="nuevo", fecha="2026-12-23T19:39:12+01:00",
         enlace="https://antxiko.github.io/FruitSearch-disassembly/",
         titulo=dict(en="Fruit Search, taken apart: a trackball it never mentions",
                     es="Fruit Search, desmontado: una bola de la que no dice nada"),
         resumen=dict(
             en="HAL Laboratory's 1983 game for the MSX, 8 KB rebuilt byte for byte and commented to 51.8%. A game of Mastermind with "
                "fruit, with whole games recorded, every figure, the full demo and its five sounds. And its secrets: it can be "
                "played with a trackball in port 2, the first game after switching on has only 127 deals, and with five girls "
                "there are fewer chances than with four.",
             es="El juego de HAL Laboratory de 1983 para MSX, 8 KB rehechos byte a byte y comentados al 51,8 %. Un Mastermind con "
                "frutas, con partidas enteras grabadas, todas las figuras, la presentación completa y sus cinco sonidos. Y sus "
                "secretos: se puede jugar con una bola en el puerto 2, la primera partida tras encender solo tiene 127 repartos, y "
                "con cinco chicas hay menos oportunidades que con cuatro.")),
    dict(id="dragonattack-publicado", clave="dragonattack",
         clase="nuevo", fecha="2026-12-23T19:34:06+01:00",
         enlace="https://antxiko.github.io/DragonAttack-disassembly/",
         titulo=dict(en="Dragon Attack, taken apart: a death with nothing touching the ship",
                     es="Dragon Attack, desmontado: una muerte sin que nada toque la nave"),
         resumen=dict(
             en="HAL Laboratory's 1983 game for the MSX, 8 KB rebuilt byte for byte and commented to 50.6%. How the dragons split, the "
                "eight rounds, everything that moves and its seven sounds. And what is hidden: a two-letter code at 500,000 points, the "
                "signature ISAT 3RD-SEP 1983, a snake that has to be shot where it is not, an extra ship that only one of the two "
                "players can get, and a loop counter that kills the ship with nothing touching it.",
             es="El juego de HAL Laboratory de 1983 para MSX, 8 KB rehechos byte a byte y comentados al 50,6 %. Cómo se parten los "
                "dragones, las ocho rondas, todo lo que se mueve y sus siete sonidos. Y lo escondido: un código de dos letras a los "
                "500.000 puntos, la firma ISAT 3RD-SEP 1983, una serpiente a la que hay que disparar donde no está, una nave extra que "
                "solo se lleva uno de los dos jugadores y una cuenta pisada que mata a la nave sin que nada la toque.")),
    dict(id="butamaru-publicado", clave="butamaru",
         clase="nuevo", fecha="2026-12-23T18:38:18+01:00",
         enlace="https://antxiko.github.io/ButamaruPants-disassembly/",
         titulo=dict(en="Butamaru Pants, taken apart: a secret code at 500,000 points",
                     es="Butamaru Pants, desmontado: un código secreto a los 500.000 puntos"),
         resumen=dict(
             en="HAL Laboratory's 1983 game for the MSX, 8 KB rebuilt byte for byte and commented to 51.9%. The exact rules, the nine "
                "rounds, every character moving and its eleven sounds. And its secrets: a two-letter code at 500,000 points that can "
                "be checked with the cartridge itself, a sweeper that grows until it cannot be jumped and ends up drawn as the hero, "
                "and imps that always turn to the right.",
             es="El juego de HAL Laboratory de 1983 para MSX, 8 KB rehechos byte a byte y comentados al 51,9 %. Las reglas exactas, "
                "las nueve rondas, todos los personajes en movimiento y sus once sonidos. Y sus secretos: un código de dos letras a "
                "los 500.000 puntos que se puede comprobar con el propio cartucho, un barrendero que crece hasta que no se puede "
                "saltar y acaba dibujado como el protagonista, y unos diablillos que siempre tiran hacia la derecha.")),
    dict(id="f1douchuuki-publicado", clave="f1douchuuki",
         clase="nuevo", fecha="2026-12-23T16:08:31+01:00",
         enlace="https://antxiko.github.io/F1Douchuuki-disassembly/",
         titulo=dict(en="F1 Douchuuki, taken apart: there is a shogi game hidden on the disk",
                     es="F1 Douchuuki, desmontado: hay un shogi escondido en el disquete"),
         resumen=dict(
             en="Namcot's 1990 racing game for the MSX2, 720 KB rebuilt byte for byte and commented to 47.9%. Sixteen circuits across "
                "Japan, all shown in full, and twenty-four drivers with joke names. On sectors nobody reads there are two screens of "
                "another company's shogi program, one of them with a horse smoking a cigar. With two players, the nitro upgrade "
                "announces itself with the wrong sentence. Also, every Japanese text translated, a newer sound engine that is never "
                "loaded, and its version of one tune.",
             es="El juego de carreras de Namcot de 1990 para MSX2, 720 KB rehechos byte a byte y comentados al 47,9 %. Dieciséis "
                "circuitos por todo Japón, enteros, y veinticuatro pilotos con nombres en broma. En los sectores que no lee nadie hay "
                "dos pantallas de un shogi de otra compañía, una con un caballo que fuma un puro. A dos jugadores, la mejora del nitro "
                "se anuncia con la frase que no es. Además, todos los textos japoneses traducidos, un motor de sonido más nuevo que no "
                "se carga nunca y su música.")),
    dict(id="diskng2-publicado", clave="diskng2",
         clase="nuevo", fecha="2026-12-23T13:25:03+01:00",
         enlace="https://antxiko.github.io/DiskNG2-disassembly/",
         titulo=dict(en="Disk NG 2, taken apart: hold down N and the music changes",
                     es="Disk NG 2, desmontado: mantén pulsada la N y cambia la música"),
         resumen=dict(
             en="Namcot's 1990 disk with six MSX games, 720 KB rebuilt byte for byte and commented to 71.8%. Holding down N while it "
                "starts brings back a tune for each game. Its Mappy plays louder than the cartridge, but a slip leaves it humming when "
                "it should be silent, and its Galaxian no longer writes over an MSX register. Also, the whole Japanese text of the title "
                "screen, translated, and a piece of the PC-98 program that formatted the disk.",
             es="El disquete de Namcot de 1990 con seis juegos de MSX, 720 KB rehechos byte a byte y comentados al 71,8 %. Con la N "
                "pulsada al arrancar, cada juego recupera su música. Su Mappy suena más fuerte que el cartucho, pero por un descuido se "
                "queda zumbando cuando debería callarse, y su Galaxian ya no escribe encima de un registro del MSX. Además, todo el "
                "texto japonés de la portada, traducido, y un trozo del programa de PC-98 que formateó el disco.")),
    dict(id="shm-publicado", clave="shm",
         clase="nuevo", fecha="2026-12-23T12:16:57+01:00",
         enlace="https://antxiko.github.io/SHM-disassembly/",
         titulo=dict(en="SHM, taken apart: free hits on the bosses",
                     es="SHM, desmontado: golpes de regalo contra los jefes"),
         resumen=dict(
             en="Namcot's 1989 into-the-screen shooter from Disk NG 2 for the MSX, 34 KB rebuilt byte for byte and commented to 47.2%. "
                "The six stages drawn from their scripts, the 17 enemies on the move, three bosses, ten weapons and fifteen sounds. And "
                "its secrets: a byte that makes the ship untouchable, a loop that runs away and hits the boss for free, a weapon that "
                "improves by opening a window and an enemy that was drawn and never used.",
             es="El juego de naves en perspectiva de Namcot de 1989 que viene en el Disk NG 2 para MSX, 34 KB rehechos byte a byte y "
                "comentados al 47,2 %. Las seis fases dibujadas desde sus guiones, los 17 enemigos en movimiento, tres jefes, diez armas "
                "y quince sonidos. Y sus secretos: un byte que hace intocable a la nave, un bucle que se desboca y da golpes de regalo "
                "al jefe, un arma que mejora con solo abrir una ventana y un enemigo dibujado que nunca se usó.")),
    dict(id="diskng1-publicado", clave="diskng1",
         clase="nuevo", fecha="2026-12-23T11:15:18+01:00",
         enlace="https://antxiko.github.io/DiskNG1-disassembly/",
         titulo=dict(en="Disk NG 1, taken apart: a copy protection with a hole in it",
                     es="Disk NG 1, desmontado: una protección anticopia con un agujero"),
         resumen=dict(
             en="Namcot's 1989 disk with six MSX games, 720 KB rebuilt byte for byte and commented to 66.4%. The menu and its six tunes "
                "for PSG and MSX-MUSIC, and the whole Japanese text of the title screen, translated. The protection looks for a sector "
                "cut short on the track, but lets through any copy where that sector reads fine. And its King & Balloon is not the "
                "cartridge: it was assembled again, with a rounder balloon and a signature nobody reads.",
             es="El disquete de Namcot de 1989 con seis juegos de MSX, 720 KB rehechos byte a byte y comentados al 66,4 %. El menú y sus "
                "seis músicas para PSG y MSX-MUSIC, y todo el texto japonés de la portada, traducido. La protección busca un sector "
                "cortado en la pista, pero deja pasar cualquier copia en la que ese sector se lea bien. Y su King & Balloon no es el del "
                "cartucho: está vuelto a ensamblar, con un globo más redondo y una firma que no lee nadie.")),
    dict(id="xvm-publicado", clave="xvm",
         clase="nuevo", fecha="2026-12-23T09:56:20+01:00",
         enlace="https://antxiko.github.io/XVM-disassembly/",
         titulo=dict(en="XVM, taken apart: the demo is your last game",
                     es="XVM, desmontado: la demo es tu última partida"),
         resumen=dict(
             en="Namcot's 1989 shooter from Disk NG 1 for the MSX, 32 KB rebuilt byte for byte and commented to 45.5%. The three stages "
                "in full, every enemy moving, which item comes out and when, and its fifteen sounds. And its secrets: the demo repeats "
                "your last game, one enemy never manages to shoot, five more never appear and the second round is the same as the first.",
             es="El juego de naves de Namcot de 1989 que viene en el Disk NG 1 para MSX, 32 KB rehechos byte a byte y comentados al "
                "45,5 %. Las tres fases enteras, todos los enemigos en movimiento, qué premio sale y cuándo, y sus quince sonidos. Y sus "
                "secretos: la demo repite tu última partida, un enemigo nunca llega a disparar, otros cinco no salen y la segunda ronda "
                "es igual que la primera.")),
    dict(id="homeruncontest-lanzadora", clave="homeruncontest",
         clase="actualiza", fecha="2026-12-23T08:45:32+01:00",
         enlace="https://antxiko.github.io/HomerunContest-disassembly/SECRETS.html",
         titulo=dict(en="Homerun Contest: the hidden woman pitcher, now pitching",
                     es="Homerun Contest: la lanzadora escondida, ahora lanzando"),
         resumen=dict(
             en="The woman pitcher in the bank the game never reads is now enlarged and animated, right and left-handed, overarm and "
                "sidearm, with the sequence of poses the game uses for the others.",
             es="La lanzadora del banco que el juego no lee nunca, ampliada y animada: diestra y zurda, por arriba y de lado, con la "
                "secuencia de posturas que el juego usa con los demás.")),
    dict(id="homeruncontest-publicado", clave="homeruncontest",
         clase="nuevo", fecha="2026-12-23T08:34:37+01:00",
         enlace="https://antxiko.github.io/HomerunContest-disassembly/",
         titulo=dict(en="Family Stadium - Homerun Contest, taken apart: the pitcher nobody has seen",
                     es="Family Stadium - Homerun Contest, desmontado: la lanzadora que nadie ha visto"),
         resumen=dict(
             en="Namcot's 1989 home run contest for the MSX2, a whole 720 KB disk rebuilt byte for byte and commented to 53.0%. How "
                "pitches and hits are worked out, the 60 players with their Japanese names, both ballparks in full and five tunes on "
                "three chips. And its secrets: a woman pitcher who was drawn and never shown, how to carry on where you lost, the bug "
                "that says you lost when you beat all 30, and a gift for the Family Stadium cartridge.",
             es="El concurso de jonrones de Namcot de 1989 para MSX2, un disquete de 720 KB entero rehecho byte a byte y comentado al "
                "53,0 %. Cómo se calculan los lanzamientos y los golpes, los 60 jugadores con sus nombres en japonés, los dos estadios "
                "enteros y cinco músicas con tres chips. Y sus secretos: una lanzadora dibujada que nunca sale, cómo seguir donde "
                "perdiste, el fallo que dice que pierdes al ganar a los 30 y un regalo para el cartucho de Family Stadium.")),
    dict(id="familystadium-publicado", clave="familystadium",
         clase="nuevo", fecha="2026-12-22T22:22:43+01:00",
         enlace="https://antxiko.github.io/FamilyStadium-disassembly/",
         titulo=dict(en="Family Stadium Pro Baseball, taken apart: 21 rosters, three hidden teams and a metro line",
                     es="Family Stadium Pro Baseball, desmontado: 21 plantillas, tres equipos escondidos y una línea de metro"),
         resumen=dict(
             en="Namcot's 1989 baseball for the MSX2, 256 KB rebuilt byte for byte and commented to 54.0%. How pitches and hits are "
                "worked out, every player with his Japanese name and figures, both ballparks in full, the pennant race and its "
                "password, 13 tunes on three chips and 17 voices. And its secrets: three hidden teams, a sound test, the companion "
                "disk and a couple of bugs.",
             es="El béisbol de Namcot de 1989 para MSX2, 256 KB rehechos byte a byte y comentados al 54,0 %. Cómo se calculan los "
                "lanzamientos y los golpes, cada jugador con su nombre en japonés y sus cifras, los dos estadios enteros, la liga y "
                "su clave, 13 músicas con tres chips y 17 voces. Y sus secretos: tres equipos escondidos, una prueba de sonido, el "
                "disquete compañero y un par de fallos.")),
    dict(id="pacmania-publicado", clave="pacmania",
         clase="nuevo", fecha="2026-12-22T20:58:47+01:00",
         enlace="https://antxiko.github.io/PacMania-disassembly/",
         titulo=dict(en="Pac-Mania, taken apart: a C program with its own make-believe MSX-DOS",
                     es="Pac-Mania, desmontado: un programa en C con su propio MSX-DOS de mentira"),
         resumen=dict(
             en="Namcot's Pac-Mania for the MSX2, 256 KB rebuilt byte for byte and commented to 58.7%. The four whole worlds in their "
                "three sets of colours, how each of the nine ghosts hunts, the 23 rounds with their fruit and special items, the "
                "theatre shows and eleven songs on PSG and MSX-MUSIC. And its secrets: a speed menu behind TAB, keys to choose the "
                "sound chip and a piece of another build.",
             es="El Pac-Mania de Namcot para MSX2, 256 KB rehechos byte a byte y comentados al 58,7 %. Los cuatro mundos enteros con "
                "sus tres juegos de colores, cómo persigue cada uno de los nueve fantasmas, las 23 rondas con sus frutas y objetos "
                "especiales, los cuentos del teatro y once canciones con PSG y MSX-MUSIC. Y sus secretos: un menú de velocidad con "
                "TAB, teclas para elegir el chip de sonido y un trozo de otra versión.")),
    dict(id="xevious-publicado", clave="xevious",
         clase="nuevo", fecha="2026-12-22T19:04:53+01:00",
         enlace="https://antxiko.github.io/Xevious-disassembly/",
         titulo=dict(en="Xevious - Fardraut Saga, taken apart: two games, one map and a hidden Pac-Man",
                     es="Xevious - Fardraut Saga, desmontado: dos juegos, un mapa y un Pac-Man escondido"),
         resumen=dict(
             en="Namcot's Xevious - Fardraut Saga for the MSX2, 256 KB rebuilt byte for byte and commented to 60.1%. The whole map and "
                "the 32 areas cut out of it, every enemy moving, the 128 waves, the texts written in the letters of Xevious and 44 "
                "sounds on PSG, MSX-MUSIC and MSX-AUDIO. And its secrets: a hidden screen with CONTINUE and a sound test, a mock "
                "ship table and a head of Pac-Man that never shows up.",
             es="El Xevious - Fardraut Saga de Namcot para MSX2, 256 KB rehechos byte a byte y comentados al 60,1 %. El mapa entero y "
                "las 32 zonas que se recortan de él, todos los enemigos en movimiento, las 128 oleadas, los textos escritos en letras "
                "de Xevious y 44 sonidos con PSG, MSX-MUSIC y MSX-AUDIO. Y sus secretos: una pantalla escondida con CONTINUE y "
                "prueba de sonido, una tabla de naves de mentira y una cabeza de Pac-Man que no sale nunca.")),
    dict(id="returnofishtar-publicado", clave="returnofishtar",
         clase="nuevo", fecha="2026-12-22T18:01:11+01:00",
         enlace="https://antxiko.github.io/ReturnOfIshtar-disassembly/",
         titulo=dict(en="The Return of Ishtar, taken apart: 128 floors and what they hide",
                     es="The Return of Ishtar, desmontado: 128 pisos y lo que esconden"),
         resumen=dict(
             en="Namcot's The Return of Ishtar for the MSX2, 256 KB rebuilt byte for byte and commented to 52.3%. The maps of all "
                "128 floors, where every door leads, what the 64 spells really do, 36 MP3s from its own sound engine and scenes "
                "played on the cartridge. And its secrets: ten hidden chests, 122 fake keys, a man asleep at his computer, "
                "three spells that do nothing and a password worth 65,535 MP.",
             es="El The Return of Ishtar de Namcot para MSX2, 256 KB rehechos byte a byte y comentados al 52,3 %. Los planos de "
                "los 128 pisos, a dónde lleva cada puerta, lo que hacen de verdad los 64 hechizos, 36 MP3 de su propio motor de "
                "sonido y escenas jugadas en el cartucho. Y sus secretos: diez cofres escondidos, 122 llaves falsas, un hombre "
                "dormido ante su ordenador, tres hechizos que no hacen nada y una palabra de paso que da 65.535 de MP.")),
    dict(id="dragonbuster-publicado", clave="dragonbuster",
         clase="nuevo", fecha="2026-12-22T15:58:44+01:00",
         enlace="https://antxiko.github.io/DragonBuster-disassembly/",
         titulo=dict(en="Dragon Buster, taken apart: 62 castles and what they hide",
                     es="Dragon Buster, desmontado: 62 castillos y lo que esconden"),
         resumen=dict(
             en="Namcot's Dragon Buster for the MSX2, 128 KB rebuilt byte for byte and commented to 58.9%. The way out and the "
                "prizes of all 62 castles, the complete plans, the weak spot of each dragon, 35 MP3s from its own sound engine "
                "and scenes played by scripts that follow the listing. And a trick: hold T, A, K and U as you cast the trophy "
                "and you are invulnerable for good. Inside there is also an enemy that never appears and a tune that never "
                "plays.",
             es="El Dragon Buster de Namcot para MSX2, 128 KB rehechos byte a byte y comentados al 58,9 %. La salida y los "
                "premios de los 62 castillos, los planos completos, el punto débil de cada dragón, 35 MP3 de su propio motor de "
                "sonido y escenas jugadas por guiones que siguen el listado. Y un truco: con T, A, K y U pulsadas al lanzar el "
                "trofeo, se es invulnerable para siempre. Dentro hay además un enemigo que no sale nunca y una canción que no "
                "suena.")),
    dict(id="minigolf-publicado", clave="minigolf",
         clase="nuevo", fecha="2026-12-22T14:46:17+01:00",
         enlace="https://antxiko.github.io/MiniGolf-disassembly/",
         titulo=dict(en="Mini Golf, taken apart: the ball that skips on water",
                     es="Mini Golf, desmontado: la bola que bota en el agua"),
         resumen=dict(
             en="Namcot's 1985 Mini Golf for the MSX, rebuilt byte for byte and commented to 47.9%. The 18 holes and the 18 "
                "greens drawn from the ROM, how clubs, wind, spin and slopes work, holes played in GIF by a script that "
                "works out every shot from the listing, a hole in one included; every text translated, the seven sounds in "
                "MP3, a SELECT nobody mentions and two Pac-Men.",
             es="El Mini Golf de Namcot de 1985 para MSX, rehecho byte a byte y comentado al 47,9 %. Los 18 hoyos y los 18 "
                "greens dibujados desde la ROM, cómo funcionan los palos, el viento, el efecto y las cuestas, hoyos jugados "
                "en GIF por un guion que calcula cada golpe con el listado, con un hoyo en uno incluido; todos los textos "
                "traducidos, los siete sonidos en MP3, un SELECT que nadie cuenta y dos Pac-Man.")),
    dict(id="warpwarp-publicado", clave="warpwarp",
         clase="nuevo", fecha="2026-12-22T14:37:23+01:00",
         enlace="https://antxiko.github.io/WarpWarp-disassembly/",
         titulo=dict(en="Warp & Warp, taken apart: the enemies that got tired of shooting",
                     es="Warp & Warp, desmontado: los enemigos que se cansan de disparar"),
         resumen=dict(
             en="Namcot's 1984 Warp & Warp for the MSX, rebuilt byte for byte and commented to 48.9%. Space, the maze and "
                "the gate between them, the runaway that comes out after three of the same colour and a rate of fire that "
                "should rise and falls, because the program reads a table of words byte by byte; two whole rounds in GIF "
                "played by a script that follows the listing, every animation, every text translated and sixteen MP3s "
                "from its own sound engine.",
             es="El Warp & Warp de Namcot de 1984 para MSX, rehecho byte a byte y comentado al 48,9 %. El espacio, el "
                "laberinto y la puerta que los une, el fugitivo que sale tras tres del mismo color y una cadencia de tiro "
                "que tenía que subir y baja, porque el programa lee una tabla de palabras de byte en byte; dos rondas "
                "enteras en GIF jugadas por un guion que sigue el listado, todas las animaciones, todos los textos "
                "traducidos y dieciséis MP3 de su propio motor de sonido.")),
    dict(id="towerofdruaga-publicado", clave="towerofdruaga",
         clase="nuevo", fecha="2026-12-22T14:28:28+01:00",
         enlace="https://antxiko.github.io/TowerOfDruaga-disassembly/",
         titulo=dict(en="The Tower of Druaga, taken apart: what every floor wants",
                     es="The Tower of Druaga, desmontado: qué pide cada planta"),
         resumen=dict(
             en="Namcot's Tower of Druaga for the MSX, rebuilt byte for byte and commented to 45.2%. How to make the chest "
                "appear on each of the 60 floors and what its treasure does, straight from the code; the 60 mazes, the "
                "enemies and their rules, a whole floor and the ending played by a script that follows the listing, 18 "
                "MP3s from its own sound engine, a power-on trick that keeps anyone from killing Gilgamesh, back stabs that "
                "work the wrong way round and six treasures that do nothing.",
             es="El Tower of Druaga de Namcot para MSX, rehecho byte a byte y comentado al 45,2 %. Cómo se saca el cofre de "
                "cada una de las 60 plantas y qué hace su tesoro, directamente del código; los 60 laberintos, los "
                "enemigos y sus reglas, una planta entera y el final jugados por un guion que sigue el listado, 18 MP3 de su "
                "propio motor de sonido, un truco al encender para que nadie mate a Gilgamesh, golpes por la espalda que "
                "van al revés y seis tesoros que no hacen nada.")),
    dict(id="tankbattalion-publicado", clave="tankbattalion",
         clase="nuevo", fecha="2026-12-22T13:19:17+01:00",
         enlace="https://antxiko.github.io/TankBattalion-disassembly/",
         titulo=dict(en="Tank Battalion, taken apart: a map no round uses",
                     es="Tank Battalion, desmontado: un mapa que ninguna ronda usa"),
         resumen=dict(
             en="Namcot's 1984 Tank Battalion for the MSX, rebuilt byte for byte and commented to 50.2%. The 16 rounds "
                "drawn from the ROM and a complete map that none of them uses, how the enemies think, what each hit is "
                "worth and the rule behind the tank upgrade; a whole round in GIF played by a script that follows the "
                "listing, the eagle destroyed, both upgrades, every text translated, seven MP3s from its own sound "
                "engine and a cartridge that calls itself \"Tank Batalion\".",
             es="El Tank Battalion de Namcot de 1984 para MSX, rehecho byte a byte y comentado al 50,2 %. Las 16 rondas "
                "dibujadas desde la ROM y un mapa completo que ninguna usa, cómo piensan los enemigos, cuánto vale cada "
                "disparo y la regla que da la mejora del tanque; una ronda entera en GIF jugada por un guion que sigue el "
                "listado, el águila destruida, las dos mejoras, todos los textos traducidos, siete MP3 de su propio motor "
                "de sonido y un cartucho que se llama a sí mismo \"Tank Batalion\".")),
    dict(id="rallyx-publicado", clave="rallyx",
         clase="nuevo", fecha="2026-12-22T12:40:36+01:00",
         enlace="https://antxiko.github.io/RallyX-disassembly/",
         titulo=dict(en="Rally-X, taken apart: a zero one byte off",
                     es="Rally-X, desmontado: un cero un byte más allá"),
         resumen=dict(
             en="Namcot's 1984 Rally-X for the MSX, rebuilt byte for byte and commented to 46.3%. A script that "
                "yields the frame to the interrupt, the four mazes drawn from the ROM at one bit per tile, the road "
                "scrolled pixel by pixel by rewriting 16 patterns, the radar and the red cars' rules; a game in GIF "
                "played by a script that follows the listing, every text translated, twelve MP3s from its own sound "
                "engine, a zero that lands one byte off and a title that loads its own code as graphics.",
             es="El Rally-X de Namcot de 1984 para MSX, rehecho byte a byte y comentado al 46,3 %. Un guion que cede "
                "el cuadro a la interrupción, los cuatro laberintos dibujados desde la ROM a un bit por casilla, la "
                "carretera deslizada píxel a píxel reescribiendo 16 patrones, el radar y las reglas de los coches "
                "rojos; una partida en GIF jugada por un guion que sigue el listado, todos los textos traducidos, doce "
                "MP3 de su propio motor de sonido, un cero que cae un byte más allá y un título que carga su propio "
                "código como gráficos.")),
    dict(id="mappy-publicado", clave="mappy",
         clase="nuevo", fecha="2026-12-21T23:21:08+01:00",
         enlace="https://antxiko.github.io/Mappy-disassembly/",
         titulo=dict(en="Mappy, taken apart: a memory viewer nobody calls",
                     es="Mappy, desmontado: un visor de memoria que nadie llama"),
         resumen=dict(
             en="Namcot's 1984 Mappy for the MSX, rebuilt byte for byte and commented to 46.7%. Five tasks that hand "
                "the frame to one another, the eight rounds of the mansion drawn from the ROM, the trampolines that "
                "wear out, the doors that push and the microwave waves; a game in GIF played by a pilot that follows "
                "the rules of the listing, every text translated, nine MP3s from its own sound engine, a debugging "
                "memory viewer behind F1-F5 and a cat sprite that is never loaded.",
             es="El Mappy de Namcot de 1984 para MSX, rehecho byte a byte y comentado al 46,7 %. Cinco tareas que se "
                "pasan el cuadro, las ocho rondas de la mansión dibujadas desde la ROM, las camas elásticas que se "
                "gastan, las puertas que empujan y las ondas del microondas; una partida en GIF jugada por un piloto "
                "que sigue las reglas del listado, todos los textos traducidos, nueve MP3 de su propio motor de "
                "sonido, un visor de memoria para depurar tras F1-F5 y un sprite de gato que nunca se carga.")),
    dict(id="kingballoon-publicado", clave="kingballoon",
         clase="nuevo", fecha="2026-12-21T20:00:00+01:00",
         enlace="https://antxiko.github.io/KingBalloon-disassembly/",
         titulo=dict(en="King & Balloon, taken apart: a test mode nobody calls",
                     es="King & Balloon, desmontado: un modo de pruebas que nadie llama"),
         resumen=dict(
             en="Namcot's 1984 King & Balloon for the MSX, rebuilt byte for byte and commented to 50.9%. Eighteen "
                "tasks that hand the frame to one another, a formation that sways by switching character sets, the "
                "trio that becomes the big balloon and the king saved by his umbrella, in GIF; the graphics "
                "decompressor, the title and the sprites read from the ROM and checked against the running "
                "cartridge, every text translated, a sound test behind CTRL+F4 and an infinite-lives mode no key "
                "turns on.",
             es="El King & Balloon de Namcot de 1984 para MSX, rehecho byte a byte y comentado al 50,9 %. Dieciocho "
                "tareas que se pasan el cuadro, una formación que se balancea cambiando de juego de caracteres, el "
                "trío que se convierte en el globo grande y el rey salvado por su paraguas, en GIF; el descompresor "
                "de gráficos, el título y los sprites leídos de la ROM y cotejados con el cartucho ejecutado, todos "
                "los textos traducidos, una prueba de sonidos tras CTRL+F4 y un modo de vidas sin fin que ninguna "
                "tecla enciende.")),
    dict(id="zukkoke-textos-traducidos", clave="zukkoke",
         clase="actualiza", fecha="2026-12-21T19:00:00+01:00",
         enlace="https://antxiko.github.io/Zukkoke-disassembly/THE-TEXTS.html",
         titulo=dict(en="Zukkoke Yajikita: the 267 texts, now translated",
                     es="Zukkoke Yajikita: los 267 textos, ya traducidos"),
         resumen=dict(
             en="Every text in the cartridge, from the people in the street to the shop names and the ways "
                "the journey can end, now sits next to its English translation, in two columns.",
             es="Todos los textos del cartucho, desde la gente de la calle hasta los nombres de las tiendas y las "
                "maneras de acabar el viaje, van ahora al lado de su traducción al castellano, a dos columnas.")),
    dict(id="galaxian-publicado", clave="galaxian",
         clase="nuevo", fecha="2026-12-21T16:00:00+01:00",
         enlace="https://antxiko.github.io/Galaxian-disassembly/",
         titulo=dict(en="Galaxian, taken apart: a million points that shows as zero",
                     es="Galaxian, desmontado: el millón de puntos que sale a cero"),
         resumen=dict(
             en="Namcot's 1984 Galaxian for the MSX, rebuilt byte for byte and commented to 66.4%. The formation "
                "drawn with characters, the stars that are four characters, the dive that works like a spring and "
                "the flagship worth 800 with its escort shot first; the title, the formation, the sprites and the "
                "tunes read from the ROM and checked against the running cartridge, a game in GIF, and the million "
                "points the score column cannot show.",
             es="El Galaxian de Namcot de 1984 para MSX, rehecho byte a byte y comentado al 66,4 %. La formación "
                "pintada con caracteres, las estrellas que son cuatro caracteres, el picado que funciona como un "
                "muelle y el jefe que vale 800 si cazas antes a su escolta; el título, la formación, los sprites y "
                "las melodías leídos de la ROM y cotejados con el cartucho ejecutado, una partida en GIF, y el "
                "millón de puntos que el marcador no puede enseñar.")),
    dict(id="galaga-publicado", clave="galaga",
         clase="nuevo", fecha="2026-12-21T13:00:00+01:00",
         enlace="https://antxiko.github.io/Galaga-disassembly/",
         titulo=dict(en="Galaga, taken apart: the GREAT nobody ever sees",
                     es="Galaga, desmontado: el GREAT que no ve nadie"),
         resumen=dict(
             en="Namcot's 1984 Galaga for the MSX, rebuilt byte for byte and commented to 77.7%. The formation "
                "painted with characters, the flight paths, the tractor beam, the challenging stages and the enemy "
                "that splits in three; the graphics, the title and the twenty sounds read from the ROM and checked "
                "against the running cartridge, games in GIF, and the GREAT at 7 million points that ends up in "
                "the colour table.",
             es="El Galaga de Namcot de 1984 para MSX, rehecho byte a byte y comentado al 77,7 %. La formación "
                "pintada con caracteres, las rutas de vuelo, el rayo tractor, los desafíos y el enemigo que se "
                "parte en tres; los gráficos, el título y los veinte sonidos leídos de la ROM y cotejados con el "
                "cartucho ejecutado, partidas en GIF, y el GREAT de los 7 millones de puntos que acaba en la "
                "tabla de colores.")),
    dict(id="digdug-publicado", clave="digdug",
         clase="nuevo", fecha="2026-12-21T01:00:00+01:00",
         enlace="https://antxiko.github.io/DigDug-disassembly/",
         titulo=dict(en="Dig Dug, taken apart: the Fygar that never breathes fire",
                     es="Dig Dug, desmontado: el Fygar que nunca escupe fuego"),
         resumen=dict(
             en="Namcot's 1984 Dig Dug for the MSX, rebuilt byte for byte and commented to 55.9%. The 16 rounds, "
                "the earth and the sprites drawn from the ROM and checked against the running cartridge, games, "
                "ghosts and fire in GIF, the sounds in MP3, how the monsters chase you, and why the fourth Fygar "
                "of every round never breathes fire.",
             es="El Dig Dug de Namcot de 1984 para MSX, rehecho byte a byte y comentado al 55,9 %. Las 16 rondas, "
                "la tierra y los sprites dibujados desde la ROM y cotejados con el cartucho ejecutado, partidas, "
                "fantasmas y fuego en GIF, los sonidos en MP3, cómo persiguen los enemigos y por qué el cuarto "
                "Fygar de cada ronda no echa fuego nunca.")),
    dict(id="pacman-publicado", clave="pacman",
         clase="nuevo", fecha="2026-12-20T23:00:00+01:00",
         enlace="https://antxiko.github.io/PacMan-disassembly/",
         titulo=dict(en="Pac-Man, taken apart: both versions of Namcot's cartridge",
                     es="Pac-Man, desmontado: las dos versiones del cartucho de Namcot"),
         resumen=dict(
             en="Namcot's 1984 Pac-Man for the MSX, both known versions rebuilt byte for byte and commented to 47%. "
                "The maze, sprites and fruit drawn from the ROM, games and cut-scenes played in GIF, the sounds in "
                "MP3, what changes from V1 to V2, and how the ghosts behave compared with the arcade.",
             es="El Pac-Man de Namcot de 1984 para MSX, sus dos versiones conocidas rehechas byte a byte y comentadas "
                "al 47 %. El laberinto, los sprites y las frutas dibujados desde la ROM, partidas e intermedios en GIF, "
                "los sonidos en MP3, qué cambia de la V1 a la V2 y cómo se portan los fantasmas frente a la recreativa.")),
    dict(id="zukkoke-publicado", clave="zukkoke",
         clase="nuevo", fecha="2026-12-20T20:00:00+01:00",
         enlace="https://antxiko.github.io/Zukkoke-disassembly/",
         titulo=dict(en="Zukkoke Yajikita Onmitsudoutyuu, taken apart: a town that is a maze",
                     es="Zukkoke Yajikita Onmitsudoutyuu, desmontado: una ciudad que es un laberinto"),
         resumen=dict(
             en="HAL Laboratory's secret mission for the MSX2 (1987), its 128 KB MegaROM rebuilt byte for byte and "
                "commented to 54.1%. The whole town of 120 screens and the 44 squares of the road and the insides "
                "drawn from the ROM, Yaji, Kita, the people and the enemies with their colours, the 267 texts, the "
                "ten songs and the road's tunes identical to openMSX, and four game-over endings the game has "
                "written and never shows.",
             es="La misión secreta de HAL Laboratory para MSX2 (1987), su MegaROM de 128 KB rehecho byte a byte y "
                "comentado al 54,1 %. La ciudad entera de 120 pantallas y las 44 casillas del camino y de dentro "
                "dibujadas desde la ROM, Yaji, Kita, la gente y los enemigos con sus colores, los 267 textos, las "
                "diez músicas y las del camino idénticas a openMSX, y cuatro finales de partida que el juego tiene "
                "escritos y nunca enseña.")),
    dict(id="ninjakun-publicado", clave="ninjakun",
         clase="nuevo", fecha="2026-12-20T16:00:00+01:00",
         enlace="https://antxiko.github.io/NinjaKun-disassembly/",
         titulo=dict(en="Ninja Kun - Ashura no Sho, taken apart: a ninja written in C",
                     es="Ninja Kun - Ashura no Sho, desmontado: un ninja escrito en C"),
         resumen=dict(
             en="UPL's ninja as HAL Laboratory published it for the MSX2 in 1987, its 128 KB MegaROM rebuilt byte "
                "for byte and commented to 42.6%. The game is written in MSX-C 1.1, with the compiler's library inside "
                "three times. The 30 scenes drawn from the ROM and identical to openMSX, the 19 enemies with their "
                "frames, the sword skeleton put together piece by piece, the seven songs identical to openMSX and "
                "four keyboard tricks read during the pause.",
             es="El ninja de UPL tal como lo publicó HAL Laboratory para MSX2 en 1987, su MegaROM de 128 KB rehecho "
                "byte a byte y comentado al 42,6 %. El juego está escrito en MSX-C 1.1, con la biblioteca del "
                "compilador dentro tres veces. Las 30 escenas dibujadas desde la ROM e iguales a openMSX, los 19 "
                "enemigos con sus cuadros, el esqueleto de la espada montado pieza a pieza, las siete canciones "
                "idénticas a openMSX y cuatro trucos del teclado que se leen en la pausa.")),
    dict(id="koronisrift-publicado", clave="koronisrift",
         clase="nuevo", fecha="2026-12-19T23:30:00+01:00",
         enlace="https://antxiko.github.io/KoronisRift-disassembly/",
         titulo=dict(en="Koronis Rift, taken apart: a fractal landscape on a cartridge",
                     es="Koronis Rift, desmontado: un paisaje fractal en un cartucho"),
         resumen=dict(
             en="The Lucasfilm Games classic as Pony Canyon published it for the MSX2 in 1987, its 256 KB MegaROM "
                "rebuilt byte for byte and commented to 41.3%. Inside is a CP/M program ported from the Amstrad CPC, "
                "served by a fake BDOS. The 3D fractal landscape transcribed routine by routine and checked against "
                "the game, the view of every rift drawn from the ROM, the 20 rock maps with their hidden messages, "
                "the 41 hulk shapes, the 3 songs identical to openMSX, and a HiSoft debugger left in the ROM.",
             es="El clásico de Lucasfilm Games tal como lo publicó Pony Canyon para MSX2 en 1987, su MegaROM de "
                "256 KB rehecho byte a byte y comentado al 41,3 %. Dentro hay un programa de CP/M traído del Amstrad "
                "CPC, servido por un BDOS de pega. El paisaje fractal en 3D transcrito rutina a rutina y cotejado con "
                "el juego, la vista de cada rift dibujada desde la ROM, los 20 mapas de roca con sus mensajes "
                "escondidos, las 41 formas de los cascos, las 3 canciones idénticas a openMSX y un depurador de "
                "HiSoft olvidado en la ROM.")),
    dict(id="barunba-graficos", clave="barunba",
         clase="actualiza", fecha="2026-12-14T21:29:17+01:00",
         enlace="https://antxiko.github.io/Barunba-disassembly/",
         titulo=dict(en="Barunba: the pictures redone, with every enemy animated",
                     es="Barunba: los dibujos rehechos, con cada enemigo animado"),
         resumen=dict(
             en="The Barunba pictures have been drawn again from the disk. The logo and the maps, which had mistakes, "
                "are now right, with the game's own colours; there are 71 animations, one per kind of enemy; and the "
                "bosses of stages 1, 2, 3 and 5 and the final one are put together whole.",
             es="Los dibujos de Barunba se han vuelto a hacer desde el disco. El logotipo y los mapas, que tenían "
                "fallos, ya están bien y con los colores del juego; hay 71 animaciones, una por cada clase de enemigo; "
                "y los jefes de las fases 1, 2, 3 y 5 y el final están montados enteros.")),
    dict(id="barunba-publicado", clave="barunba",
         clase="nuevo", fecha="2026-12-12T23:55:00+01:00",
         enlace="https://antxiko.github.io/Barunba-disassembly/",
         titulo=dict(en="Barunba, taken apart: Namcot's 1990 disk and the source it forgot",
                     es="Barunba, desmontado: el disco de Namcot de 1990 y la fuente que se olvidó"),
         resumen=dict(
             en="Namcot's 1990 MSX2 disk, its 109 modules rebuilt byte for byte and commented to 42.7%. The stage "
                "scripts read with Namco's own EN.MAC and EM.EXT, left on the disk and translated; the maps of the "
                "five stages and the ending drawn from the disk; stages, bosses and ending in GIFs played in our "
                "own emulator; the tunes from its PSG engine, checked against the game; and the secrets: a tune and "
                "a file nobody plays, a development disk's directory, the test keys and an ending that needs "
                "128 KB of VRAM.",
             es="El disco de Namcot de 1990 para MSX2, sus 109 módulos rehechos byte a byte y comentados al "
                "42,7 %. Los guiones de las fases leídos con EN.MAC y EM.EXT, la fuente de Namco que se quedó en "
                "el disco, traducida; los mapas de las cinco fases y el final dibujados desde el disco; fases, "
                "jefes y final en GIF jugados en nuestro propio emulador; las músicas de su motor de PSG, cotejadas "
                "con el juego; y los secretos: una música y un fichero que nadie toca, el directorio de un disco "
                "de desarrollo, las teclas de prueba y un final que necesita 128 KB de VRAM.")),
    dict(id="rambo-publicado", clave="rambo",
         clase="nuevo", fecha="2026-12-12T23:45:00+01:00",
         enlace="https://antxiko.github.io/Rambo-disassembly/",
         titulo=dict(en="Rambo, taken apart: Pack-In-Video's 1985 cartridge",
                     es="Rambo, desmontado: el cartucho de Pack-In-Video de 1985"),
         resumen=dict(
             en="Pack-In-Video's 1985 cartridge, its 32 KB rebuilt byte for byte and commented to 40.2%. The whole "
                "map at 1:1 drawn from the ROM, with its 63 enemies and 23 special points; every sprite and how a "
                "figure is a black sprite over two coloured characters; the demo and the three endings played by "
                "the cartridge and matching openMSX; four tunes checked against its PSG; and the secrets: the test "
                "mode, the forgotten third launcher, the protection against copying to RAM and a message for "
                "RYUU-chan.",
             es="El cartucho de Pack-In-Video de 1985, sus 32 KB rehechos byte a byte y comentados al 40,2 %. El "
                "mapa entero a 1:1 dibujado desde la ROM, con sus 63 enemigos y 23 puntos especiales; cada sprite "
                "y cómo una figura es un sprite negro sobre dos caracteres de color; la demostración y los tres "
                "finales jugados por el cartucho e iguales a openMSX; cuatro músicas cotejadas con su PSG; y los "
                "secretos: el modo de pruebas, la tercera lanzadera olvidada, la protección contra la copia en RAM "
                "y un mensaje para RYUU-chan.")),
    dict(id="psychoworld-publicado", clave="psychoworld",
         clase="nuevo", fecha="2026-12-12T23:30:00+01:00",
         enlace="https://antxiko.github.io/PsychoWorld-disassembly/",
         titulo=dict(en="Psycho World, taken apart: Hertz's ESP girl and the disk that is a game",
                     es="Psycho World, desmontado: la chica ESP de Hertz y el disco que es un juego"),
         resumen=dict(
             en="Hertz's 1988 MSX2 disk, its 76 modules rebuilt byte for byte and commented to 79.7%. The story "
                "scenes, the logo and every world's map drawn from the disk with its enemies; bosses and scenes in "
                "GIFs played in our own emulator; the 19 tunes in MSX-MUSIC and PSG from its own sound engines; "
                "and the secrets: the protection that demands a bad sector, the hidden development mode, the key "
                "that swaps the buttons and the power that quotes Dragon Quest.",
             es="El disco de Hertz de 1988 para MSX2, sus 76 módulos rehechos byte a byte y comentados al 79,7 %. "
                "Las escenas de la historia, el rótulo y el mapa de cada mundo dibujados desde el disco con sus "
                "enemigos; jefes y escenas en GIF jugados en nuestro propio emulador; las 19 músicas en MSX-MUSIC "
                "y PSG, de sus propios motores; y los secretos: la protección que exige un sector estropeado, el "
                "modo de desarrollo escondido, la tecla que cambia los botones y el poder que cita a Dragon "
                "Quest.")),
    dict(id="magicalkidwiz-publicado", clave="magicalkidwiz",
         clase="nuevo", fecha="2026-12-11T23:45:00+01:00",
         enlace="https://antxiko.github.io/MagicalKidWiz-disassembly/",
         titulo=dict(en="Magical Kid Wiz, taken apart: Sony's boy wizard and his three dragons",
                     es="Magical Kid Wiz, desmontado: el niño mago de Sony y sus tres dragones"),
         resumen=dict(
             en="Sony's 1986 cartridge made by Seibu Kaihatsu, its 32 KB rebuilt byte for byte and commented to "
                "40.7%. The three rounds as 1:1 maps drawn from the ROM, with each round's doors; every sprite with "
                "the routine that places it; the eight enemy types, the big enemy and the three dragons in GIFs "
                "played by the cartridge; nine tunes checked against openMSX; and the secrets: invisible dragons, "
                "fake princesses, the joystick cheat, 1-5-0 and the test joystick.",
             es="El cartucho de Sony de 1986 hecho por Seibu Kaihatsu, sus 32 KB rehechos byte a byte y comentados "
                "al 40,7 %. Las tres rondas en mapas 1:1 dibujados desde la ROM, con las puertas de cada ronda; cada "
                "sprite con la rutina que lo coloca; los ocho tipos de enemigo, el enemigo grande y los tres "
                "dragones en GIF jugados por el cartucho; nueve músicas cotejadas con openMSX; y los secretos: "
                "dragones invisibles, princesas de mentira, el truco de la palanca, el 1-5-0 y la palanca de "
                "pruebas.")),
    dict(id="gorbyspipeline-publicado", clave="gorbyspipeline",
         clase="nuevo", fecha="2026-12-11T23:30:00+01:00",
         enlace="https://antxiko.github.io/GorbysPipeline-disassembly/",
         titulo=dict(en="Gorby no Pipeline Daisakusen, taken apart: Compile's pipe puzzle on disk",
                     es="Gorby no Pipeline Daisakusen, desmontado: el puzle de tuberías de Compile en disquete"),
         resumen=dict(
             en="Compile and Tokuma Shoten's 1991 puzzle game for the MSX2, its disk rebuilt byte for byte from 14 "
                "modules and commented to 51.3%. Every picture drawn from the disk and every stage played by our bot "
                "in GIF, with the visitors, the map from Japan to Moscow and the special pieces. The 14 tunes in PSG, "
                "MSX-MUSIC and MSX-AUDIO checked frame by frame against the game, and the bugs measured: the water "
                "that vanishes going down, levels 10 and 11, the missing Z, and the development disk's file list.",
             es="El puzle de Compile y Tokuma Shoten de 1991 para MSX2, su disquete rehecho byte a byte desde 14 "
                "módulos y comentado al 51,3 %. Cada imagen dibujada desde el disco y cada fase jugada por nuestro bot "
                "en GIF, con las visitas, el mapa de Japón a Moscú y las piezas especiales. Las 14 músicas en PSG, "
                "MSX-MUSIC y MSX-AUDIO cotejadas cuadro a cuadro con el juego, y los fallos medidos: el agua que "
                "desaparece al bajar, los niveles 10 y 11, la Z que falta y la lista de ficheros del disco de "
                "desarrollo.")),
    dict(id="puyopuyo-bailes-misiones", clave="puyopuyo",
         clase="actualiza", fecha="2026-12-11T09:00:00+01:00",
         enlace="https://antxiko.github.io/PuyoPuyo-disassembly/THE-PICTURES.html",
         titulo=dict(en="Puyo Puyo: the ending's dances with arms, and the 52 missions in large",
                     es="Puyo Puyo: los bailes con brazos del final, y las 52 misiones en grande"),
         resumen=dict(
             en="The four puyos that dance with their arms in the ending, in a close-up GIF with the waits cut "
                "short, drawn by our code from block 19 of the disk. And every one of the 52 mission boards "
                "now opens in large, with sharp pixels, when clicked.",
             es="Los cuatro puyos que bailan con los brazos en el final, en un GIF de cerca y sin las esperas, "
                "dibujados por nuestro código desde el bloque 19 del disco. Y cada uno de los 52 tableros de "
                "las misiones se abre ahora en grande, con los píxeles nítidos, al pulsarlo.")),
    dict(id="puyopuyo-publicado", clave="puyopuyo",
         clase="nuevo", fecha="2026-12-10T10:15:00+01:00",
         enlace="https://antxiko.github.io/PuyoPuyo-disassembly/",
         titulo=dict(en="Puyo Puyo, taken apart: Compile's puzzle game on disk, played by our own code",
                     es="Puyo Puyo, desmontado: el puzle de Compile en disquete, jugado con código nuestro"),
         resumen=dict(
             en="Compile's 1991 puzzle game for the MSX2, its disk rebuilt byte for byte from 28 modules and "
                "commented to 53.3%. The game transcribed into Python and every picture drawn from the disk: the "
                "falling pairs, chains and scoring, the five ENDLESS levels, Carbuncle and the big puyo, the 52 "
                "missions, two players with their garbage, and the ending, all played in GIF. The 11 tunes in PSG, "
                "MSX-MUSIC and MSX-AUDIO from the game's own engine, and the secrets: I or T at the start for other "
                "pieces, the hidden credits, and the file list of the development disk.",
             es="El puzle de Compile de 1991 para MSX2, su disquete rehecho byte a byte desde 28 módulos y comentado "
                "al 53,3 %. El juego transcrito a Python y cada imagen dibujada desde el disco: las parejas que caen, "
                "las cadenas y los puntos, los cinco niveles del ENDLESS, Carbuncle y el puyo grande, las 52 "
                "misiones, dos jugadores con su basura y el final, todo jugado en GIF. Las 11 músicas en PSG, "
                "MSX-MUSIC y MSX-AUDIO desde el motor del propio juego, y los secretos: la I o la T al empezar para "
                "otras piezas, los créditos escondidos y la lista de ficheros del disco de desarrollo.")),
    dict(id="eggerland2-voces", clave="eggerland2",
         clase="actualiza", fecha="2026-12-10T01:00:00+01:00",
         enlace="https://antxiko.github.io/Eggerland2-disassembly/THE-MUSIC.html",
         titulo=dict(en="Eggerland 2: the 15 sampled voices, the two silent ones too",
                     es="Eggerland 2: las 15 voces digitalizadas, también las dos mudas"),
         resumen=dict(
             en="The cartridge's 15 voices in MP3, said by its own code on our Z80 and checked against openMSX "
                "change for change, on the same cycle (17,870 changes). Voices 3 and 4, which the game asks for when "
                "a timed room is won but never plays, can be heard on the secrets page. Also: why some rooms look "
                "like nothing but water (the currents are drawn as still water), and the audio players in the "
                "tables of both Eggerlands, which showed up as a thin strip, are fixed.",
             es="Las 15 voces del cartucho en MP3, dichas por su propio código en nuestro Z80 y cotejadas con "
                "openMSX cambio a cambio, en el mismo ciclo (17.870 cambios). La 3 y la 4, que el juego pide al "
                "ganar una sala contrarreloj pero no toca nunca, se oyen en los secretos. Además: por qué "
                "algunas salas parecen solo agua (las corrientes se pintan como agua quieta), y arreglados los "
                "reproductores de las tablas de los dos Eggerland, que salían como una tira.")),
    dict(id="eggerland2-publicado", clave="eggerland2",
         clase="nuevo", fecha="2026-12-09T23:30:00+01:00",
         enlace="https://antxiko.github.io/Eggerland2-disassembly/",
         titulo=dict(en="Eggerland 2, taken apart: HAL's maze of 100 rooms",
                     es="Eggerland 2, desmontado: el laberinto de 100 salas de HAL"),
         resumen=dict(
             en="HAL Laboratory's 1986 Eggerland 2 (Meikyuu Shinwa) for the MSX: the 128 KB MegaROM rebuilt byte for "
                "byte and commented to 40.1%, not a byte unexplained. The 100 rooms and the 22 of the special zone "
                "drawn 1:1 from the ROM and the whole maze put together, the puzzles and their prizes, the password, "
                "the demo played by the game's routines in Python and the eleven tunes checked against openMSX. And "
                "the secrets: HAL and a room number on the password screen, two silent voices, a password that hangs.",
             es="El Eggerland 2 (Meikyuu Shinwa) de HAL Laboratory de 1986 para MSX: la MegaROM de 128 KB rehecha "
                "byte a byte y comentada al 40,1 %, sin un byte sin explicar. Las 100 salas y las 22 de la zona "
                "especial dibujadas 1:1 desde la ROM y el laberinto entero montado, los acertijos y sus premios, la "
                "clave, la demostración jugada por las rutinas del juego en Python y las once músicas cotejadas con "
                "openMSX. Y los secretos: HAL y un número de sala en la pantalla de la clave, dos voces mudas, una "
                "clave que cuelga.")),
    dict(id="eggerlandmystery-demo-desde-la-rom", clave="eggerlandmystery",
         clase="actualiza", fecha="2026-12-09T20:00:00+01:00",
         enlace="https://antxiko.github.io/EggerlandMystery-disassembly/THE-GAME.html",
         titulo=dict(en="Eggerland Mystery: the demo and the sprites, from the ROM too",
                     es="Eggerland Mystery: la demostración y los dibujos, también desde la ROM"),
         resumen=dict(
             en="The demo GIF is now played by the game's own routines turned into Python, and checked against the "
                "running cartridge: same RAM, VRAM and VDP at all 627 waiting points. The characters' sprite pairs and "
                "colours are read from the code, which also shows the cracked egg (0x74) that was listed as unused.",
             es="El GIF de la demostración lo juegan ahora las rutinas del propio juego pasadas a Python, cotejadas "
                "con el cartucho en marcha: la misma RAM, VRAM y VDP en los 627 puntos de espera. Las parejas y "
                "colores de los personajes se leen del código, que enseña además el huevo resquebrajado (0x74) que "
                "figuraba como sin uso.")),
    dict(id="eggerlandmystery-desde-la-rom", clave="eggerlandmystery",
         clase="actualiza", fecha="2026-12-08T23:30:00+01:00",
         enlace="https://antxiko.github.io/EggerlandMystery-disassembly/THE-ROUNDS.html",
         titulo=dict(en="Eggerland Mystery: every round and screen drawn from the ROM",
                     es="Eggerland Mystery: todas las rondas y pantallas dibujadas desde la ROM"),
         resumen=dict(
             en="The 105 rounds, the 10 BONUS rooms and the eleven fixed screens (title, menu, passwords, GAME OVER, "
                "the editor) are no longer captures: our own code draws them from the ROM following the game's "
                "routines, and the running cartridge only checks them, with 0 different pixels.",
             es="Las 105 rondas, las 10 salas BONUS y las once pantallas fijas (título, menú, claves, GAME OVER, el "
                "editor) ya no son capturas: las dibuja nuestro propio código desde la ROM siguiendo las rutinas del "
                "juego, y el cartucho en marcha solo las coteja, con 0 píxeles distintos.")),
    dict(id="eggerlandmystery-publicado", clave="eggerlandmystery",
         clase="nuevo", fecha="2026-12-08T21:00:00+01:00",
         enlace="https://antxiko.github.io/EggerlandMystery-disassembly/",
         titulo=dict(en="Eggerland Mystery, taken apart: HAL's 105 rounds and the special word",
                     es="Eggerland Mystery, desmontado: las 105 rondas de HAL y la palabra especial"),
         resumen=dict(
             en="HAL Laboratory's 1985 Eggerland Mystery for the MSX: the 32 KB cartridge rebuilt byte for byte and "
                "commented to 40.5%, not a byte unexplained. All 105 rounds and 10 BONUS rooms drawn 1:1, the 20 "
                "passwords and the special word for rounds 101-105, the round editor, the characters in their "
                "colours and the six tunes checked against openMSX. And the secrets: a demo that replays your last "
                "game, music that speeds up without hearts, STOP and CTRL.",
             es="El Eggerland Mystery de HAL Laboratory de 1985 para MSX: el cartucho de 32 KB rehecho byte a byte "
                "y comentado al 40,5 %, sin un byte sin explicar. Las 105 rondas y las 10 salas BONUS dibujadas 1:1, "
                "las 20 claves y la palabra especial de las rondas 101-105, el editor de rondas, los personajes con "
                "sus colores y las seis músicas cotejadas con openMSX. Y los secretos: una demostración que repite "
                "tu última partida, la música que se acelera sin corazones, STOP y CTRL.")),
    dict(id="vaxol-publicado", clave="vaxol",
         clase="nuevo", fecha="2026-12-08T15:00:00+01:00",
         enlace="https://antxiko.github.io/Vaxol-disassembly/",
         titulo=dict(en="Vaxol, taken apart: how Heart Soft's robot is drawn",
                     es="Vaxol, desmontado: cómo se dibuja el robot de Heart Soft"),
         resumen=dict(
             en="Heart Soft's 1987 Vaxol for the MSX: the 128 KB MegaROM rebuilt byte for byte and commented to "
                "40.1%, not a byte unexplained. How it is drawn in SCREEN 2 (every object pre-drawn in 8 sizes, "
                "checked against openMSX), the five stages played in our own emulator, its 8 songs identical to openMSX and the stage texts with their letter table. Inside: a full "
                "energy cheat checked in openMSX, the Y + A + S continue, a CTRL+STOP exit nobody calls and the "
                "programmer's signature written over the header.",
             es="El Vaxol de Heart Soft de 1987 para MSX: el MegaROM de 128 KB rehecho byte a byte y comentado al "
                "40,1 %, sin un byte sin explicar. Cómo se dibuja en SCREEN 2 (cada objeto pregrabado en 8 tamaños, "
                "cotejado con openMSX), las cinco fases jugadas en un emulador propio, sus 8 canciones idénticas a openMSX y los textos de fase con su tabla de letras. Dentro: un "
                "truco de energía llena cotejado en openMSX, el continuar con Y + A + S, una salida con "
                "CTRL+STOP que nadie llama y la firma del programador escrita sobre la cabecera.")),
    dict(id="choroq-gif", clave="choroq",
         clase="actualiza", fecha="2026-12-05T13:45:00+01:00",
         enlace="https://antxiko.github.io/ChoroQ-disassembly/THE-CARS.html",
         titulo=dict(en="Choro Q: the enemies and the eight rounds in motion",
                     es="Choro Q: los enemigos y las ocho rondas en marcha"),
         resumen=dict(
             en="New GIFs from the cartridge running: each of the three enemy types followed across the whole world "
                "(the white one throwing its ball), a crash, a squash, the red car after building a car, and the eight "
                "rounds in motion with every enemy moving.",
             es="GIF nuevos del cartucho en marcha: cada uno de los tres tipos de enemigo seguido por el mundo entero "
                "(el blanco tirando su bola), un choque, un aplastamiento, el coche rojo tras montar un coche y las ocho "
                "rondas en marcha con todos los enemigos moviéndose.")),
    dict(id="choroq-publicado", clave="choroq",
         clase="nuevo", fecha="2026-12-05T13:00:00+01:00",
         enlace="https://antxiko.github.io/ChoroQ-disassembly/",
         titulo=dict(en="Choro Q, taken apart: Taito's toy car that builds cars",
                     es="Choro Q, desmontado: el cochecito de Taito que monta coches"),
         resumen=dict(
             en="Taito's 1984 Choro Q for the MSX, licensed by Takara: the 16 KB cartridge rebuilt byte for byte and "
                "commented to 55.3%, not a byte unexplained. The eight rounds drawn whole by the cartridge, every "
                "sprite with who puts it, the five tunes through its own engine (checked against openMSX's PSG) and a "
                "car built from its three parts in GIF. Inside: the floor tables that only let you climb while "
                "moving, the C + Q + digit round select, a return that runs through the sprite drawings and comes "
                "back unharmed, and a VDP call with its registers swapped.",
             es="Choro Q de Taito de 1984 para MSX, con licencia de Takara: el cartucho de 16 KB rehecho byte a byte y "
                "comentado al 55,3 %, sin un byte sin explicar. Las ocho rondas pintadas enteras por el cartucho, todos "
                "los dibujos con quién los pone, las cinco músicas por su propio motor (cotejadas con el PSG de "
                "openMSX) y un coche montado con sus tres piezas en GIF. Dentro: las tablas de suelos que solo dejan "
                "subir en marcha, la elección de ronda con C + Q + cifra, una vuelta que pasa por los dibujos de los "
                "sprites y vuelve sin daño, y una llamada al VDP con los registros al revés.")),
    dict(id="trueno-publicado", clave="trueno",
         clase="nuevo", fecha="2026-12-05T00:18:42+01:00",
         enlace="https://antxiko.github.io/CapitanTrueno-disassembly/",
         titulo=dict(en="El Capitán Trueno, taken apart: Dinamic's comic-book knight on a two-sided tape",
                     es="El Capitán Trueno, desmontado: el caballero del tebeo de Dinamic en una cinta de dos caras"),
         resumen=dict(
             en="Dinamic and Gamesoft's 1989 El Capitán Trueno for the MSX, both sides of its tape rebuilt byte for "
                "byte from ten listings commented to 42.6%, not a byte unexplained. The 57-screen castle of part 1 "
                "drawn from its data and identical to what the game paints, the four scrolling stretches of part 2 "
                "assembled whole, every sprite and scenery piece with who uses it, and games played in GIF at the "
                "MSX's pace. Inside: the password 625138 that opens part 2, the testing values the BASIC loader "
                "erases, a remote debugging monitor left by Gamesoft, MS-DOS messages on the tape, two different sets "
                "of credits and no music at all.",
             es="El Capitán Trueno de Dinamic y Gamesoft de 1989 para MSX, las dos caras de su cinta rehechas byte a "
                "byte con diez listados comentados al 42,6 %, sin un byte sin explicar. El castillo de 57 pantallas de "
                "la parte 1 dibujado desde sus datos e idéntico a lo que pinta el juego, los cuatro tramos con "
                "desplazamiento de la parte 2 montados enteros, todos los dibujos y piezas del decorado con quién "
                "los usa, y partidas en GIF al ritmo del MSX. Dentro: la clave 625138 que abre la parte 2, los valores "
                "de prueba que borra el cargador BASIC, un monitor de depuración que dejó Gamesoft, mensajes de "
                "MS-DOS en la cinta, dos créditos distintos y ni una música.")),
    dict(id="crusader-publicado", clave="crusader",
         clase="nuevo", fecha="2026-12-04T23:30:00+01:00",
         enlace="https://antxiko.github.io/Crusader-disassembly/",
         titulo=dict(en="Crusader, taken apart: Pony Canyon's knight, written by Compile",
                     es="Crusader, desmontado: el caballero de Pony Canyon, escrito por Compile"),
         resumen=dict(
             en="Pony Canyon's 1985 cartridge for MSX, its 32 KB rebuilt byte for byte and commented to 43.6%. The "
                "seven kinds of scene played by the cartridge in GIF and decoded whole from the ROM, each enemy in its own GIF, an unused eighth scene map, the 11 tunes from its own engine identical to "
                "openMSX, all 122 sprite drawings with who loads them (two unused), and the secrets from the code: a "
                "TEST MODE opened with A, O, W and SELECT, the initials of its programmer Wao Ishimaru, with eight "
                "switches and a sound test; choosing the scene with SELECT and INS; a good ending that never returns; "
                "and three bugs checked on the running cartridge.",
             es="El cartucho de Pony Canyon de 1985 para MSX, sus 32 KB rehechos byte a byte y comentados al 43,6 %. "
                "Los siete tipos de escena jugados por el cartucho en GIF y descodificados enteros de la ROM, cada enemigo en su GIF, un octavo mapa de escena sin uso, las 11 músicas de su propio motor idénticas "
                "a openMSX, los 122 dibujos de sprite con quién los carga (dos sin uso), y los secretos sacados del "
                "código: un TEST MODE que se abre con A, O, W y SELECT, las iniciales de su programador Wao Ishimaru, "
                "con ocho interruptores y prueba de sonido; elegir escena con SELECT e INS; un final bueno que no "
                "vuelve; y tres fallos comprobados en el cartucho ejecutado.")),
    dict(id="tetrisbps-disquete", clave="tetrisbps",
         clase="actualiza", fecha="2026-12-04T22:00:00+01:00",
         enlace="https://antxiko.github.io/TetrisBPS-disassembly/CARTRIDGE-AND-DISK.html",
         titulo=dict(en="Tetris by BPS: the disk too, with a photo for the end of every round",
                     es="El Tetris de BPS: tambi&eacute;n el disquete, con una foto para el final de cada ronda"),
         resumen=dict(
             en="The disk version taken apart and rebuilt byte for byte, all 1440 sectors explained. Where the "
                "cartridge shows one picture at the end of a round, the disk shows six SCREEN 8 photos, one per round, "
                "identical to openMSX; its title and map are other drawings, the credits come in pages, and the "
                "sector 41 protection is checked at start-up and before every game. The music is the same, byte for "
                "byte. And what the other two disks change: the joystick, the protection and one instrument of "
                "TECHNOTRIS.",
             es="La versi&oacute;n en disquete desmontada y rehecha byte a byte, con sus 1440 sectores explicados. "
                "Donde el cartucho ense&ntilde;a una imagen al acabar cada ronda, el disco ense&ntilde;a seis fotos "
                "de SCREEN 8, una por ronda, id&eacute;nticas a openMSX; su t&iacute;tulo y su mapa son otros "
                "dibujos, los cr&eacute;ditos van por p&aacute;ginas, y la protecci&oacute;n del sector 41 se mira al "
                "arrancar y antes de cada partida. La m&uacute;sica es la misma, byte a byte. Y lo que cambian los "
                "otros dos disquetes: el mando, la protecci&oacute;n y un instrumento de TECHNOTRIS.")),
    dict(id="tetrisbps-publicado", clave="tetrisbps",
         clase="nuevo", fecha="2026-12-04T12:00:00+01:00",
         enlace="https://antxiko.github.io/TetrisBPS-disassembly/",
         titulo=dict(en="Tetris by BPS, taken apart: a game in C with two arrangements of every song",
                     es="El Tetris de BPS, desmontado: un juego en C con dos arreglos de cada canci&oacute;n"),
         resumen=dict(
             en="Bullet-Proof Software's 1988 Tetris for the MSX2: its 128 KB ROM rebuilt byte for byte from 15 "
                "listings, not a byte unexplained. A program written in C (the compiler's library is still there) "
                "that runs entirely in RAM, with Goblin Sound's music engine in page 0 RAM. The 7 songs in their "
                "MSX-MUSIC and PSG arrangements, identical to openMSX register by register; the four screens, the "
                "pieces, blocks and letters drawn from the ROM; games in GIF at the MSX's pace. Inside: a hidden sound "
                "test (hold space while switching on), a demo that records your last game, a sleeping bug in the music "
                "engine and the factory high scores, headed by one of the programmers.",
             es="El Tetris de Bullet-Proof Software de 1988 para MSX2: su ROM de 128 KB rehecha byte a byte con 15 "
                "listados, sin un byte sin explicar. Un programa escrito en C (sigue dentro la biblioteca del "
                "compilador) que corre entero en la RAM, con el motor de m&uacute;sica de Goblin Sound en la RAM de "
                "la p&aacute;gina 0. Las 7 canciones en sus arreglos de MSX-MUSIC y de PSG, id&eacute;nticas a openMSX "
                "registro a registro; las cuatro pantallas, las piezas, los bloques y las letras sacados de la ROM; "
                "partidas en GIF al ritmo del MSX. Dentro: una prueba de sonido escondida (el espacio pulsado al "
                "encender), una demostraci&oacute;n que se graba con la &uacute;ltima partida, un fallo dormido en el "
                "motor de m&uacute;sica y los records de f&aacute;brica, encabezados por uno de los programadores.")),
    dict(id="nuclearbowls-publicado", clave="nuclearbowls",
         clase="nuevo", fecha="2026-12-04T05:00:00+01:00",
         enlace="https://antxiko.github.io/NuclearBowls-disassembly/",
         titulo=dict(en="Nuclear Bowls, taken apart: Diabolic's first game, on tape",
                     es="Nuclear Bowls, desmontado: el primer juego de Diabolic, en cinta"),
         resumen=dict(
             en="Diabolic's 1986 Nuclear Bowls for the MSX, published by Zigurat: its tape rebuilt byte for byte from "
                "a BASIC loader and eight listings, not a byte unexplained. The map of the 45 rooms built by the game's "
                "own code, every sprite and the 143 room drawings checked against the game's routine, the music "
                "identical to openMSX, the voice of the loading, and a game in GIF at the MSX's pace. Inside: the way "
                "to the end (the lift that needs an object, the reactor's two parts, the eight switches with a random "
                "combination that end the game if the reactor is not mended), a hidden room drawn over another, bytes "
                "the loader never copies, and 1986 on the menu but 1987 at the end.",
             es="El Nuclear Bowls de Diabolic de 1986 para MSX, publicado por Zigurat: su cinta rehecha byte a byte "
                "con un cargador en BASIC y ocho listados, sin un byte sin explicar. El mapa de las 45 salas montado "
                "por el propio c&oacute;digo del juego, todos los sprites y los 143 dibujos de las salas comprobados "
                "con la rutina del juego, la m&uacute;sica id&eacute;ntica a openMSX, la voz de la carga y una partida "
                "en GIF al ritmo del MSX. Dentro: el camino hasta el final (el ascensor que pide un objeto, las dos "
                "piezas del reactor, los ocho interruptores con una combinaci&oacute;n al azar que acaban la partida "
                "si el reactor no est&aacute; arreglado), una sala escondida que se dibuja encima de otra, bytes que "
                "el cargador nunca copia, y 1986 en el men&uacute; pero 1987 en el final.")),
    dict(id="mutanzone-publicado", clave="mutanzone",
         clase="nuevo", fecha="2026-12-04T04:00:00+01:00",
         enlace="https://antxiko.github.io/MutanZone-disassembly/",
         titulo=dict(en="Mutan Zone, taken apart: Opera Soft's two-sided tape",
                     es="Mutan Zone, desmontado: la cinta de dos caras de Opera Soft"),
         resumen=dict(
             en="Opera Soft's 1989 Mutan Zone for the MSX, both sides of its tape rebuilt byte for byte from five "
                "listings commented to 42.0%, not a byte unexplained. Both levels drawn whole from their data with "
                "every object in place, every sprite checked against the game's own drawing routine, the four songs "
                "identical to openMSX, and the demo Opera recorded on the tape, the shooting minigame, the 3D maze and "
                "the flying bike played in GIF at the MSX's pace. Inside: two keyboard cheats (CHARLY for infinite "
                "lives, EGOS so enemies don't kill), title screens that hand out the lives of the game, colour keys, "
                "continuing from a checkpoint with BS, part 1 routines left unused inside part 2, and MSX-DOS left "
                "on the tape.",
             es="El Mutan Zone de Opera Soft de 1989 para MSX, las dos caras de su cinta rehechas byte a byte con "
                "cinco listados comentados al 42,0 %, sin un byte sin explicar. Los dos niveles enteros dibujados "
                "desde sus datos con cada objeto en su sitio, todos los dibujos comprobados con la propia rutina de "
                "pintar del juego, las cuatro músicas idénticas a openMSX, y la demo que Opera grabó en la cinta, el "
                "minijuego de tiro, el laberinto en 3D y la aeromoto jugados en GIF al ritmo del MSX. Dentro: dos "
                "trucos de teclado (CHARLY para vidas infinitas, EGOS para que los enemigos no maten), "
                "presentaciones que reparten las vidas de la partida, teclas de color, seguir desde un punto de "
                "control con BS, rutinas de la parte 1 sin usar dentro de la parte 2 y MSX-DOS en la cinta.")),
    dict(id="nyancle-publicado", clave="nyancle",
         clase="nuevo", fecha="2026-12-04T03:00:00+01:00",
         enlace="https://antxiko.github.io/NyancleRacing-disassembly/",
         titulo=dict(en="Nyancle Racing, taken apart: Bit2's hovercraft race on disk",
                     es="Nyancle Racing, desmontado: la carrera de aerodeslizadores de Bit2 en disquete"),
         resumen=dict(
             en="Bit2 and Matsushita's 1988 Nyancle Racing for the MSX2, its 720 KB disk rebuilt byte for byte from "
                "nine modules commented to 41.4%, every one of its 1,440 sectors with an owner. The 15 courses drawn "
                "by the game's own routine, the title, the start, a leg, the routes, the pits and the ending played "
                "in GIF, the songs in PSG and MSX-MUSIC identical to openMSX in 56 recordings, every text translated "
                "with the game's own letter table, and every picture with its palette. Inside: the copy protection "
                "of sector 0x0E, an unused letter sheet, a debug counter skipped by a jump, a bug that never lets "
                "you brush the left side, a pause that shows 10 lives as a ball, an old MSX-DOS disk underneath, and "
                "the code it shares with Quinpl, whose disk keeps Nyancle's MSX2+ picture byte for byte.",
             es="El Nyancle Racing de Bit2 y Matsushita de 1988 para MSX2, su disquete de 720 KB rehecho byte a byte "
                "con nueve módulos comentados al 41,4 %, cada uno de sus 1.440 sectores con dueño. Los 15 circuitos "
                "dibujados por la propia rutina del juego, el título, la salida, un tramo, los caminos, los boxes y "
                "el final jugados en GIF, las canciones en PSG y MSX-MUSIC idénticas a openMSX en 56 grabaciones, "
                "todos los textos traducidos con la tabla de letras del propio juego, y todas las imágenes con su "
                "paleta. Dentro: la protección del sector 0x0E, una hoja de letras sin usar, un contador de "
                "depuración que salta un jr, un fallo por el que nunca se roza por la izquierda, una pausa que "
                "enseña 10 vidas como una bola, un disco de MSX-DOS debajo, y el código que comparte con Quinpl, "
                "cuyo disco guarda la imagen de MSX2+ de Nyancle byte a byte.")),
    dict(id="quinpl-publicado", clave="quinpl",
         clase="nuevo", fecha="2026-12-03T23:30:00+01:00",
         enlace="https://antxiko.github.io/Quinpl-disassembly/",
         titulo=dict(en="Quinpl, taken apart: Bit2's cartridge and its MSX2+ disk",
                     es="Quinpl, desmontado: el cartucho de Bit2 y su disco para MSX2+"),
         resumen=dict(
             en="Bit2's 1988 Quinpl for the MSX2, its 256 KB MegaROM rebuilt byte for byte and commented to 40.0%, "
                "and its MSX2+ disk, 24 modules rebuilt byte for byte too. The 52 stages built by the game, the demos "
                "and the six bosses in GIF, the 13 songs in PSG and MSX-MUSIC and the disk's new ones identical to "
                "openMSX, the SCREEN 12 pictures, every text translated and a routine by routine table between both "
                "versions. Inside: the titles and a whole picture of Nyancle, Bit2's other game; demos that read Z80 "
                "code as input; a typo in the ending; a bug of the disk that leaves the second ending silent; and the "
                "code it shares with Konami's Gryzor, discovered by Manuel Pazos.",
             es="El Quinpl de Bit2 de 1988 para MSX2, su MegaROM de 256 KB rehecho byte a byte y comentado al 40,0 %, "
                "y su disco para MSX2+, 24 módulos rehechos byte a byte también. Las 52 fases montadas por el juego, "
                "las demos y los seis jefes en GIF, las 13 canciones en PSG y MSX-MUSIC y las nuevas del disco "
                "idénticas a openMSX, las imágenes de SCREEN 12, todos los textos traducidos y una tabla rutina a "
                "rutina entre las dos versiones. Dentro: los letreros y una imagen entera de Nyancle, el otro juego de "
                "Bit2; demos que leen código Z80 como pulsaciones; una errata en el final; un fallo del disco que deja "
                "mudo el segundo final; y el código que comparte con el Gryzor de Konami, que descubrió Manuel Pazos.")),
    dict(id="bosconian-publicado", clave="bosconian",
         clase="nuevo", fecha="2026-12-03T12:00:00+01:00",
         enlace="https://antxiko.github.io/Bosconian-disassembly/",
         titulo=dict(en="Bosconian, taken apart: Namco&rsquo;s space shooter on the MSX",
                     es="Bosconian, desmontado: el matamarcianos de Namco en MSX"),
         resumen=dict(
             en="Namcot's 1984 Bosconian for the MSX, its 16 KB cartridge rebuilt byte for byte (the 32 KB dump sees "
                "each half twice) and commented to 40.6%. The whole game runs inside the VDP interrupt as cooperative "
                "tasks. The eight maps at full size, games played in GIF by an automatic pilot on our own emulator, "
                "the four tunes from its own engine and the digitised BLAST OFF voice, all identical to openMSX "
                "(3,504 samples a second), the five conditions, and the secrets, checked in the running game: a round bonus cut off by an "
                "unconditional jump, frame-by-frame play in the pause and RED!! for taking too long.",
             es="El Bosconian de Namcot de 1984 para MSX, su cartucho de 16 KB rehecho byte a byte (el volcado de 32 "
                "KB ve cada mitad dos veces) y comentado al 40,6 %. Todo el juego corre dentro de la interrupción del "
                "VDP repartido en tareas. Los ocho mapas a tamaño real, partidas jugadas en GIF por un piloto "
                "automático en nuestro emulador, las cuatro músicas de su propio motor y la voz digitalizada de BLAST "
                "OFF, idénticas a openMSX (3.504 muestras por segundo), las cinco condiciones y los secretos, "
                "comprobados en el juego ejecutado: una bonificación de ronda desconectada por un salto sin condición, el cuadro a cuadro "
                "de la pausa y el RED!! por tardar.")),
    dict(id="babylon-publicado", clave="babylon",
         clase="nuevo", fecha="2026-12-02T23:55:00+01:00",
         enlace="https://antxiko.github.io/LupinBabylon-disassembly/",
         titulo=dict(en="Lupin III - Babylon no Ougon Densetsu, taken apart: the second Toho Lupin",
                     es="Lupin III - Babylon no Ougon Densetsu, desmontado: el segundo Lupin de Toho"),
         resumen=dict(
             en="Toho's 1988 Lupin III game for the MSX2, its 128 KB MegaROM rebuilt byte for byte and commented to "
                "55.1%. The 7 stages drawn room by room from the ROM with their enemies and treasures, the enemies "
                "played in GIF with our own emulator, the 14 songs from its own engine identical to openMSX frame by "
                "frame, every text of the woman from Babylon translated, every graphic in the ROM, and the secrets "
                "from the code, checked in the running game: the SETDMODE pause code for endless lives and the stage "
                "you choose on the keyboard when continuing.",
             es="El Lupin III de Toho de 1988 para MSX2, su MegaROM de 128 KB rehecho byte a byte y comentado al "
                "55,1 %. Las 7 fases dibujadas habitación a habitación desde la ROM con sus enemigos y tesoros, los "
                "enemigos jugados en GIF con nuestro emulador, las 14 músicas de su propio motor idénticas a openMSX "
                "cuadro a cuadro, todos los textos de la mujer de Babilonia traducidos, todos los gráficos de la ROM "
                "y los secretos sacados del código y comprobados en el juego ejecutado: la clave SETDMODE de la pausa "
                "(vidas sin fin) y la fase que se elige con el teclado al continuar.")),
    dict(id="cagliostro-publicado", clave="cagliostro",
         clase="nuevo", fecha="2026-12-02T23:30:00+01:00",
         enlace="https://antxiko.github.io/LupinCagliostro-disassembly/",
         titulo=dict(en="Lupin III - Cagliostro no Shiro, taken apart: the first Toho game in the series",
                     es="Lupin III - Cagliostro no Shiro, desmontado: el primer Toho de la serie"),
         resumen=dict(
             en="Toho's 1987 Lupin III game for the MSX2, its 128 KB MegaROM rebuilt byte for byte and commented to "
                "44.2%. The 7 stages built room by room by the game's own routines, the enemies, the Count and "
                "Clarisse played in GIF, the 8 songs from its own engine identical to openMSX frame by frame, the "
                "texts and the French ending translated, every graphic in the ROM, and the secrets from the code: two "
                "passwords that reboot the computer, one that makes Lupin invincible, and how every password is made.",
             es="El Lupin III de Toho de 1987 para MSX2, su MegaROM de 128 KB rehecho byte a byte y comentado al "
                "44,2 %. Las 7 fases montadas habitación a habitación por las propias rutinas del juego, los enemigos, "
                "el Conde y Clarisse jugados en GIF, las 8 músicas de su propio motor idénticas a openMSX cuadro a "
                "cuadro, los textos y el final en francés traducidos, todos los gráficos de la ROM y los secretos "
                "sacados del código: dos contraseñas que reinician el ordenador, una que hace invencible a Lupin y "
                "cómo se fabrica cada contraseña.")),
    dict(id="malaya-publicado", clave="malaya",
         clase="nuevo", fecha="2026-12-02T23:00:00+01:00",
         enlace="https://antxiko.github.io/MalayaNoHihou-disassembly/",
         titulo=dict(en="Malaya no Hihou, taken apart: the first Pony Canyon game in the series",
                     es="Malaya no Hihou, desmontado: el primer Pony Canyon de la serie"),
         resumen=dict(
             en="Pony Canyon's 1988 adventure for the MSX2, its 128 KB MegaROM rebuilt byte for byte and commented to "
                "40.7%. The 508 screens of the world built by the game's own routines, the enemies and bosses played in "
                "GIF, the 10 songs from its own engine identical to openMSX frame by frame, the 92 messages and the "
                "ending translated, and the secrets from the code: the DEBUG password, the music test and a hidden "
                "screen selector. Plus a signature in the ROM that is not in the credits.",
             es="La aventura de Pony Canyon de 1988 para MSX2, su MegaROM de 128 KB rehecho byte a byte y comentado al "
                "40,7 %. Las 508 pantallas del mundo montadas por las propias rutinas del juego, los enemigos y jefes "
                "jugados en GIF, las 10 canciones de su propio motor idénticas a openMSX cuadro a cuadro, los 92 "
                "mensajes y el final traducidos, y los secretos sacados del código: la contraseña DEBUG, la prueba de "
                "músicas y un selector de pantallas escondido. Y una firma en la ROM que no está en los créditos.")),
    dict(id="higemaru-mapas-reales", clave="higemaru",
         clase="actualiza", fecha="2026-12-02T18:48:02+01:00",
         enlace="https://antxiko.github.io/HigemaruMakaijima-disassembly/THE-MAPS.html",
         titulo=dict(en="Higemaru Makaijima: the maps at full resolution",
                     es="Higemaru Makaijima: los mapas a resolución real"),
         resumen=dict(
             en="The islands and the sea are still shown at a quarter on the page, now without blurring, and clicking "
                "any of them opens it at 1:1 (one screen, 256 x 240) instead of at half size. The sea, before and "
                "after the earthquake, now has its full-size version too.",
             es="Las islas y el mar se siguen viendo a un cuarto en la página, ahora sin difuminar, y pinchando en "
                "cualquiera se abre a 1:1 (una pantalla, 256 x 240) en vez de a la mitad. El mar, antes y después del "
                "temblor, también tiene ya su versión a tamaño real.")),
    dict(id="malaya-mapa-real", clave="malaya",
         clase="actualiza", fecha="2026-12-02T18:46:05+01:00",
         enlace="https://antxiko.github.io/MalayaNoHihou-disassembly/THE-MAP.html",
         titulo=dict(en="Malaya no Hihou: the map at full resolution",
                     es="Malaya no Hihou: el mapa a resolución real"),
         resumen=dict(
             en="Every picture on the map page now comes in two: a scaled-down one to look at and, by clicking it, "
                "the real one at 1:1, each screen at 256 x 144, with no filter blurring the pixels.",
             es="Cada imagen de la página del mapa va ahora en dos: una reducida para verla y, pinchando, la real a "
                "1:1, cada pantalla a 256 x 144, sin filtros que difuminen el píxel.")),
    dict(id="alcazar-fuente", clave="alcazar",
         clase="actualiza", fecha="2026-12-02T18:39:57+01:00",
         enlace="https://antxiko.github.io/Alcazar-disassembly/THE-TEXTS.html",
         titulo=dict(en="Alcazar: the font, character by character, with its codes",
                     es="Alcazar: la fuente, carácter a carácter, con sus códigos"),
         resumen=dict(
             en="The font picture was a strip with no codes the page shrank until it could not be read. Now it is a "
                "grid with each character's code, and the text is fixed: D and B are small capitals, not big ones, "
                "and 0x11, 0x12 and 0x25 are the comma and two full stops.",
             es="La imagen de la fuente era una tira sin códigos que la página encogía hasta no leerse. Ahora es una "
                "rejilla con el código de cada carácter, y el texto está corregido: la D y la B son versalitas, no "
                "mayúsculas grandes, y el 0x11, el 0x12 y el 0x25 son la coma y dos puntos.")),
    dict(id="malaya-el-mapa", clave="malaya",
         clase="actualiza", fecha="2026-12-02T18:28:23+01:00",
         enlace="https://antxiko.github.io/MalayaNoHihou-disassembly/THE-MAP.html",
         titulo=dict(en="Malaya no Hihou: the map redone, in 5 stages, with its areas and doors",
                     es="Malaya no Hihou: el mapa rehecho, en 5 fases, con sus zonas y puertas"),
         resumen=dict(
             en="The old map was the world list ten by ten. Now it is walked as the game walks it: 605 positions, 484 "
                "screens, edges crossed by their tiles' collision (walls, ladders, the jump with and without boots), "
                "doors to their labels, and the 5 stages each great door closes (STAGE n CLEAR). One diagram per "
                "stage, each area drawn in its shape and named from what its villagers say. On the way, a "
                "correction: the 29 'screens with broken objects' in Curiosities were gaps in the list that also "
                "serve as door labels; the game never enters them.",
             es="El mapa de antes era la lista del mundo de diez en diez. Ahora se recorre como lo recorre el juego: "
                "605 posiciones, 484 pantallas, bordes que se cruzan según el choque de sus casillas (paredes, "
                "escaleras, el salto con y sin botas), puertas a su etiqueta y las 5 fases que cierra cada puerta "
                "grande (STAGE n CLEAR). Un esquema por fase, cada zona dibujada a su forma y con el nombre que le "
                "dan sus vecinos. De paso, una corrección: las 29 «pantallas con objetos rotos» de Curiosidades eran "
                "huecos de la lista que hacen también de etiqueta de las puertas; el juego no entra nunca.")),
    dict(id="sdsnatcher-cinco-caras", clave="sdsnatcher",
         clase="actualiza", fecha="2026-12-02T18:00:00+01:00",
         enlace="https://antxiko.github.io/SDSnatcher-disassembly/THE-FACES.html",
         titulo=dict(en="SD Snatcher: the five pictures that were missing, with the whole scene played",
                     es="SD Snatcher: los cinco cuadros que faltaban, jugando la escena entera"),
         resumen=dict(
             en="Gibson's body, Harry and Mika wounded, Random Hajile and the map of Sid Garden laid over Moscow's "
                "depend on what the game has loaded before, so they are now drawn by playing the scene as the game "
                "does: the script's flags, the area's entry, the scripts that come first (the door loads Gibson's "
                "body) and the event run by the game's own interpreter. All 25 faces are on the page.",
             es="El cadáver de Gibson, Harry y Mika heridos, Random Hajile y el mapa de Sid Garden sobre el de Moscú "
                "dependen de lo que el juego ha cargado antes, así que ahora se pintan jugando la escena como el "
                "juego: las banderas del guion, la entrada en el área, los guiones que van antes (la puerta carga el "
                "cadáver de Gibson) y el evento lanzado por el propio intérprete. Las 25 caras, en la página.")),
    dict(id="alcazar-musicas", clave="alcazar",
         clase="actualiza", fecha="2026-12-02T14:57:12+01:00",
         enlace="https://antxiko.github.io/Alcazar-disassembly/THE-SOUND.html",
         titulo=dict(en="Alcazar: the two tunes in MP3",
                     es="Alcazar: las dos músicas en MP3"),
         resumen=dict(
             en="The kingdom map and the throne, played by the cartridge itself and checked against openMSX write by "
                "write: 0 frames different. The map tune goes up a step every pass and takes eight to repeat.",
             es="El mapa del reino y el trono, tocadas por el propio cartucho y cotejadas con openMSX escritura a "
                "escritura: 0 cuadros distintos. La del mapa sube un escalón en cada vuelta y tarda ocho en repetirse.")),
    dict(id="alcazar-publicado", clave="alcazar",
         clase="nuevo", fecha="2026-12-02T14:39:55+01:00",
         enlace="https://antxiko.github.io/Alcazar-disassembly/",
         titulo=dict(en="Alcazar - The Forgotten Fortress: the commented disassembly",
                     es="Alcazar - The Forgotten Fortress: el desensamblado comentado"),
         resumen=dict(
             en="Activision's 1985 cartridge, reassembled byte for byte and commented to 40.1%. It never calls the BIOS, "
                "runs the whole game inside the interrupt and translates SN76489 sound commands to the AY. Four kingdoms, "
                "seven demons, every sprite with who draws it, and a level with no raft.",
             es="El cartucho de Activision de 1985, reensamblado byte a byte y comentado al 40,1 %. No llama nunca a la "
                "BIOS, juega entero dentro de la interrupción y traduce al AY órdenes de sonido del SN76489. Cuatro "
                "reinos, siete demonios, cada sprite con quién lo pone y un nivel sin balsa.")),
    dict(id="higemaru-publicado", clave="higemaru",
         clase="nuevo", fecha="2026-12-02T12:00:00+01:00",
         enlace="https://antxiko.github.io/HigemaruMakaijima-disassembly/",
         titulo=dict(en="Higemaru Makaijima, taken apart: the first Capcom game in the series",
                     es="Higemaru Makaijima, desmontado: el primer Capcom de la serie"),
         resumen=dict(
             en="Capcom's 1987 sea adventure for the MSX2, its 128 KB MegaROM rebuilt byte for byte and commented to "
                "44.8%. The sea, the seven islands, the hidden island and the pirate ships painted from the ROM, the ten "
                "bosses, the enemies and Higemaru played in GIF, the 17 tunes from its own engine checked against "
                "openMSX, the 25 messages translated, and the secrets from the code: the earthquake that raises a new "
                "island, the STOP + SELECT reset and the two endings.",
             es="La aventura marinera de Capcom de 1987 para MSX2, su MegaROM de 128 KB rehecho byte a byte y comentado "
                "al 44,8 %. El mar, las siete islas, la isla escondida y los barcos piratas pintados desde la ROM, los "
                "diez jefes, los enemigos y Higemaru jugados en GIF, las 17 músicas de su propio motor cotejadas con "
                "openMSX, los 25 mensajes traducidos y los secretos sacados del código: el temblor que hace salir una "
                "isla nueva, el reinicio de STOP + SELECT y los dos finales.")),
    dict(id="golvellius-fallos-titulo", clave="golvellius",
         clase="actualiza", fecha="2026-12-01T23:30:00+01:00",
         enlace="https://antxiko.github.io/Golvellius-disassembly/SECRETS.html",
         titulo=dict(en="Golvellius: two bugs in the title words, and three hints only at random",
                     es="Golvellius: dos fallos en las palabras del título y tres pistas solo al azar"),
         resumen=dict(
             en="At power-on the first word typed on the title only works if it has 8 letters (the RAM starts at "
                "zero and the words are padded with spaces), and the letter counter is also the password pointer. "
                "Three hints are read only in the random-hint house, a hidden entrance that needs exactly 30 sword "
                "swings, and the two caves without a boss say ANOTHER CAVE.",
             es="Al encender, la primera palabra que se escribe en el título solo vale si tiene 8 letras (la RAM "
                "empieza a cero y las palabras van con espacios), y el contador de letras es también el puntero de "
                "la contraseña. Tres pistas solo se leen en la casa de la pista al azar, una entrada escondida que "
                "pide exactamente 30 espadazos, y las dos cuevas sin jefe dicen ANOTHER CAVE.")),
    dict(id="golvellius-publicado", clave="golvellius",
         clase="nuevo", fecha="2026-12-01T21:00:00+01:00",
         enlace="https://antxiko.github.io/Golvellius-disassembly/",
         titulo=dict(en="Golvellius, taken apart: the first Compile game in the series",
                     es="Golvellius, desmontado: el primer Compile de la serie"),
         resumen=dict(
             en="Compile's 1987 action adventure for the MSX, its 128 KB MegaROM rebuilt byte for byte and commented to "
                "45.4%. The 144-screen world and the 11 caves painted from the ROM, the enemies and the eight bosses "
                "played in GIF, the 35 tunes from its own engine checked against openMSX, every text translated, and "
                "the secrets from the code: ten words on the title that change Kelesis's face, a sound test hidden "
                "on the first screen and the 73 hidden entrances.",
             es="La aventura de acción de Compile de 1987 para MSX, su MegaROM de 128 KB rehecho byte a byte y comentado "
                "al 45,4 %. El mundo de 144 pantallas y las 11 cuevas pintados desde la ROM, los enemigos y los ocho "
                "jefes jugados en GIF, las 35 músicas de su propio motor cotejadas con openMSX, todos los textos "
                "traducidos y los secretos sacados del código: diez palabras en el título que cambian la cara de "
                "Kelesis, una prueba de sonido escondida en la primera pantalla y las 73 entradas escondidas.")),
    dict(id="sdsnatcher-caras-escenas", clave="sdsnatcher",
         clase="actualiza", fecha="2026-11-30T14:16:00+01:00",
         enlace="https://antxiko.github.io/SDSnatcher-disassembly/",
         titulo=dict(en="SD Snatcher: the enemies with their colours, every zone, all the texts, the faces and the scenes",
                     es="SD Snatcher: los enemigos con sus colores, todas las zonas, todos los textos, las caras y las escenas"),
         resumen=dict(
             en="The enemies redone with the palette of the place where they fight (70 GIFs, each with its area), the "
                "maps with photos of the game taken in every area (91 parts checked against the map), the texts of the "
                "36 rooms translated into English and Spanish, 20 character faces drawn by the game itself, and the "
                "scenes played by the game: the prologue, the scene on disk 3 and the ending, 35 GIFs with their 161 "
                "lines translated.",
             es="Los enemigos rehechos con la paleta del sitio donde pelean (70 GIF, cada uno con su área), los mapas "
                "con fotos del juego llevado a cada área (91 partes cotejadas con el mapa), los textos de las 36 salas "
                "traducidos al inglés y al español, 20 caras de personajes pintadas por el propio juego y las escenas "
                "jugadas por el juego: el prólogo, la escena del disco 3 y el final, 35 GIF con sus 161 frases "
                "traducidas.")),
    dict(id="sdsnatcher-publicado", clave="sdsnatcher",
         clase="nuevo", fecha="2026-11-29T23:40:00+01:00",
         enlace="https://antxiko.github.io/SDSnatcher-disassembly/",
         titulo=dict(en="SD Snatcher, taken apart: the action RPG on three disks",
                     es="SD Snatcher, desmontado: el RPG de acción en tres disquetes"),
         resumen=dict(
             en="Konami's 1990 action RPG for the MSX2, its three disks rebuilt byte for byte from 71 modules and "
                "the copy protection explained (a sector that has to fail). The 24 zones of Neo Kobe painted from the "
                "disks, 66 enemies in GIFs where the combat code plays a turn, the floating-point interpreter of the "
                "combat and its curves, the 35 items, the opening translated, and 95 tunes played by the game's own "
                "driver on its SCC+ cartridge with RAM, checked against openMSX.",
             es="El RPG de acción de Konami de 1990 para MSX2, sus tres discos rehechos byte a byte desde 71 módulos "
                "y la protección anticopia explicada (un sector que tiene que fallar). Las 24 zonas de Neo Kobe "
                "pintadas desde los discos, 66 enemigos en GIF donde el código del combate juega un turno, el "
                "intérprete de coma flotante del combate y sus curvas, los 35 objetos, la apertura traducida y 95 "
                "músicas tocadas por el propio controlador en su cartucho SCC+ con RAM, cotejadas con openMSX.")),
    dict(id="kgcex-publicado", clave="kgcex",
         clase="nuevo", fecha="2026-11-28T21:36:00+01:00",
         enlace="https://antxiko.github.io/KonamiGameCollectionExtra-disassembly/",
         titulo=dict(en="Konami Game Collection Extra, taken apart: three cartridges and four MSX2 mini-games",
                     es="Konami Game Collection Extra, desmontado: tres cartuchos y cuatro minijuegos MSX2"),
         resumen=dict(
             en="The fifth and last disk (1989, 番外編): Pippols, Hyper Rally and Road Fighter against their cartridges, "
                "and four mini-games that only exist here, read from their code: Tsururin Kun (steal the monk's "
                "mochi), Hyper Somen (noodles down two bamboo chutes), Title Awase (pairs) and Ago Board (in a row, "
                "with captures). A test routine left in Title Awase and a tune nobody plays. The disk rebuilt byte "
                "for byte; the menus and 22 SCC tunes, checked against openMSX.",
             es="El quinto y último disco (1989, 番外編): Pippols, Hyper Rally y Road Fighter contra sus cartuchos, y "
                "cuatro minijuegos que solo existen aquí, leídos de su código: Tsururin Kun (robarle mochis al monje), "
                "Hyper Somen (fideos por dos cañas de bambú), Title Awase (parejas) y Ago Board (en raya, con capturas). "
                "Una rutina de pruebas olvidada en Title Awase y una música que nadie toca. El disco rehecho byte a "
                "byte; los menús y 22 músicas SCC, cotejados con openMSX.")),
    dict(id="kgc4-publicado", clave="kgc4",
         clase="nuevo", fecha="2026-11-28T21:05:00+01:00",
         enlace="https://antxiko.github.io/KonamiGameCollection4-disassembly/",
         titulo=dict(en="Konami Game Collection Vol. 4, taken apart: five sports cartridges",
                     es="Konami Game Collection Vol. 4, desmontado: cinco cartuchos de deporte"),
         resumen=dict(
             en="Soccer, Ping Pong, Golf, Hyper Olympic 2 and Hyper Sports 3 on one disk (1988, RA009): the disk rebuilt "
                "byte for byte and every byte that differs from each cartridge explained. Soccer moves its variables "
                "0x800 bytes down, Golf had an anti-copy trap that the disk switches off and Ping Pong takes 32 KB for "
                "a 16 KB game. The title, the menu and the 13 SCC tunes, checked against openMSX.",
             es="Soccer, Ping Pong, Golf, Hyper Olympic 2 e Hyper Sports 3 en un disco (1988, RA009): el disco rehecho "
                "byte a byte y cada byte distinto de cada cartucho, explicado. Soccer baja sus variables 0x800 bytes, "
                "Golf traía una trampa anticopia que el disco desactiva y Ping Pong ocupa 32 KB para un juego de 16. "
                "El título, el menú y las 13 músicas SCC, cotejados con openMSX.")),
    dict(id="kgc3-despachador", clave="kgc3",
         clase="actualiza", fecha="2026-11-28T21:00:00+01:00",
         enlace="https://antxiko.github.io/KonamiGameCollection3-disassembly/",
         titulo=dict(en="Konami Game Collection Vol. 3: a table in Nemesis that was shown as code",
                     es="Konami Game Collection Vol. 3: una tabla de Nemesis que salía como código"),
         resumen=dict(
             en="In the sound-cartridge Nemesis, 10 bytes at 0xA01F were listed as code: they are the table after the "
                "call to the dispatcher, the cartridge's with its five addresses shifted. The cause was the coverage "
                "tool counting the menu's code at 0xA000 as the game's; a new test now checks that no data block covers "
                "an executed address.",
             es="En el Nemesis del cartucho de sonido, 10 bytes de 0xA01F salían como código: son la tabla que sigue a "
                "la llamada al despachador, la del cartucho con sus cinco direcciones corridas. La causa era que la "
                "herramienta de cobertura contaba como del juego el código del menú en 0xA000; un test nuevo comprueba "
                "que ningún bloque de datos cubre una dirección ejecutada.")),
    dict(id="kgc3-publicado", clave="kgc3",
         clase="nuevo", fecha="2026-11-28T18:00:00+01:00",
         enlace="https://antxiko.github.io/KonamiGameCollection3-disassembly/",
         titulo=dict(en="Konami Game Collection Vol. 3, taken apart: five shoot'em ups and two Nemesis",
                     es="Konami Game Collection Vol. 3, desmontado: cinco matamarcianos y dos Nemesis"),
         resumen=dict(
             en="TwinBee, Super Cobra, Sky Jaguar, Time Pilot and Nemesis on one disk (1989, RA008): the disk rebuilt "
                "byte for byte and every byte that differs from each cartridge explained. Nemesis comes twice, whole "
                "in the SCC cartridge's RAM or without the BIOS reading each stage from the disk; Sky Jaguar stores "
                "its graphics uncompressed and Time Pilot loses two menu options. The title, the menu and the 35 SCC "
                "tunes, checked against openMSX.",
             es="TwinBee, Super Cobra, Sky Jaguar, Time Pilot y Nemesis en un disco (1989, RA008): el disco rehecho "
                "byte a byte y cada byte distinto de cada cartucho, explicado. Nemesis viene dos veces, entero en la "
                "RAM del cartucho SCC o sin la BIOS leyendo del disco cada fase; Sky Jaguar lleva sus gráficos sin "
                "comprimir y Time Pilot pierde dos opciones del menú. El título, el menú y las 35 músicas SCC, "
                "cotejados con openMSX.")),
    dict(id="kgc1-publicado", clave="kgc1",
         clase="nuevo", fecha="2026-11-27T22:47:00+01:00",
         enlace="https://antxiko.github.io/KonamiGameCollection1-disassembly/",
         titulo=dict(en="Konami Game Collection Vol. 1, taken apart: four cartridges and a King's Valley editor",
                     es="Konami Game Collection Vol. 1, desmontado: cuatro cartuchos y un editor de King's Valley"),
         resumen=dict(
             en="Two disks (1988, RA006): Knightmare, Antarctic Adventure, Yie Ar Kung-Fu and Yie Ar Kung-Fu II, "
                "with every byte that differs from each cartridge explained; and a 60-stage King's Valley with a "
                "hidden fourth keyword and a stage editor. Both disks rebuilt byte for byte; the screens and the "
                "16 SCC tunes, checked against openMSX.",
             es="Dos discos (1988, RA006): Knightmare, Antarctic Adventure, Yie Ar Kung-Fu y Yie Ar Kung-Fu II, con "
                "cada byte distinto de cada cartucho explicado; y un King's Valley de 60 fases con una cuarta clave "
                "escondida y un editor de fases. Los dos discos rehechos byte a byte; las pantallas y las 16 "
                "músicas SCC, cotejadas con openMSX.")),
    dict(id="kgc2-publicado", clave="kgc2",
         clase="nuevo", fecha="2026-11-27T17:24:43+01:00",
         enlace="https://antxiko.github.io/KonamiGameCollection2-disassembly/",
         titulo=dict(en="Konami Game Collection Vol. 2, taken apart: five cartridges on one disk",
                     es="Konami Game Collection Vol. 2, desmontado: cinco cartuchos en un disquete"),
         resumen=dict(
             en="Konami's Boxing, Konami's Tennis, Billiards, Hyper Olympic 1 and Hyper Sports 2 on one disk (1988, "
                "RA007): the disk rebuilt byte for byte and every byte that differs from each cartridge explained. "
                "Konami switched off its own anti-copy traps to run them in RAM and turned Billiards into Video "
                "Hustler with a keyboard menu. The title, the menu and the 14 SCC tunes, checked against openMSX.",
             es="Konami's Boxing, Konami's Tennis, Billiards, Hyper Olympic 1 e Hyper Sports 2 en un disco (1988, "
                "RA007): el disco rehecho byte a byte y cada byte distinto de cada cartucho, explicado. Konami "
                "desactivó sus propias trampas anticopia para que corran en RAM y convirtió Billiards en Video "
                "Hustler con un menú para teclado. El título, el menú y las 14 músicas SCC, cotejados con openMSX.")),
    dict(id="f1spirit3d-dibujos-limpios", clave="f1spirit3d",
         clase="actualiza", fecha="2026-11-27T10:08:20+01:00",
         enlace="https://antxiko.github.io/F1Spirit3DSpecial-disassembly/THE-PICTURES.html",
         titulo=dict(en="F-1 Spirit 3D Special: the video memory pictures, fixed",
                     es="F-1 Spirit 3D Special: las imágenes de la memoria de vídeo, arregladas"),
         resumen=dict(
             en="The four video memory pages of nine screens, now with only what each screen's program writes: every "
                "byte is stamped with the frame it was written in, and leftovers of earlier screens show as black. The "
                "SCREEN 12 car of the title is painted as YJK. Title, opening disk, menus, bodies, settings, race, pits, "
                "podium and end of the season.",
             es="Las cuatro páginas de la memoria de vídeo de nueve pantallas, ahora solo con lo que escribe el programa "
                "de cada una: cada byte lleva el cuadro en que se escribió, y los restos de pantallas anteriores salen "
                "en negro. El coche en SCREEN 12 del título se pinta como YJK. Título, disco de apertura, menús, "
                "carrocerías, ajustes, carrera, boxes, podio y fin de temporada.")),
    dict(id="f1spirit3d-publicado", clave="f1spirit3d",
         clase="nuevo", fecha="2026-11-27T09:30:22+01:00",
         enlace="https://antxiko.github.io/F1Spirit3DSpecial-disassembly/",
         titulo=dict(en="F-1 Spirit 3D Special, taken apart: three disks for the MSX2+",
                     es="F-1 Spirit 3D Special, desmontado: tres disquetes para MSX2+"),
         resumen=dict(
             en="The 3D Formula 1 that Konami and Panasoft made together (1988): the three disks rebuilt byte for byte and the 19 modules "
                "commented to 59.8%. The 20 tunes, with MSX-MUSIC and without it, every text translated, "
                "the video memory of each screen, the podium and the end of the season, and BATTLE "
                "between two MSX joined by a joystick cable, with the wiring.",
             es="La Fórmula 1 en 3D que hicieron a medias Konami y Panasoft (1988): los tres discos rehechos byte a byte y los 19 "
                "módulos comentados al 59,8 %. Las 20 músicas, con MSX-MUSIC y sin ella, todos los "
                "textos traducidos, la memoria de vídeo de cada pantalla, el podio y el fin de temporada, "
                "y el BATTLE entre dos MSX unidos por un cable de mando a mando, con su esquema.")),
    dict(id="snatcher-informe-de-fx", clave="snatcher",
         clase="actualiza", fecha="2026-11-26T20:00:00+01:00",
         enlace="https://antxiko.github.io/Snatcher-disassembly/",
         titulo=dict(en="Snatcher: what FX found while translating it, fixed and checked",
                     es="Snatcher: lo que encontró FX al traducirlo, arreglado y comprobado"),
         resumen=dict(
             en="FX (Félix Espina) used the disassembly to translate Snatcher into Spanish and sent "
                "what he found. Now `make` works from a clean clone, the script reader knows four more "
                "orders (and the map shows seven menu options it was losing), the text pages are cut "
                "where the script enters them, and the leftovers that are not text are marked. And a "
                "new curiosity: sixteen names of Konami's team, Hideo Kojima among them, hidden as "
                "answers in the Gaudi's file of people.",
             es="FX (Félix Espina) usó el desensamblado para traducir Snatcher al castellano y mandó "
                "lo que encontró. Ahora `make` funciona desde un clon limpio, el lector del guion "
                "conoce cuatro órdenes más (y el mapa enseña siete opciones de menú que se perdía), las "
                "páginas de texto se cortan donde entra el guion y los restos que no son texto salen "
                "marcados. Y una curiosidad nueva: dieciséis nombres del equipo de Konami, entre ellos "
                "Hideo Kojima, escondidos como respuestas en el fichero de personas de la Gaudí.")),
    dict(id="f1spirit-paginas", clave="f1spirit",
         clase="actualiza", fecha="2026-11-26T13:38:24+01:00",
         titulo=dict(en="F-1 Spirit: the web in three blocks",
                     es="F-1 Spirit: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="colt36-paginas", clave="colt36",
         clase="actualiza", fecha="2026-11-26T13:36:28+01:00",
         titulo=dict(en="Colt 36: the web in three blocks",
                     es="Colt 36: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="alehop-paginas", clave="alehop",
         clase="actualiza", fecha="2026-11-26T13:36:24+01:00",
         titulo=dict(en="Ale Hop!: the web in three blocks",
                     es="Ale Hop!: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="stardust-paginas", clave="stardust",
         clase="actualiza", fecha="2026-11-26T13:36:21+01:00",
         titulo=dict(en="Stardust: the web in three blocks",
                     es="Stardust: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="elevatoraction-sg-sprites-musica", clave="elevatoraction-sg",
         clase="actualiza", fecha="2026-11-26T13:34:51+01:00",
         enlace="https://antxiko.github.io/ElevatorAction-SG1000-disassembly/THE-MUSIC.html",
         titulo=dict(en="Elevator Action (SG-1000): sprites and music from your own ROM",
                     es="Elevator Action (SG-1000): los sprites y la m&uacute;sica con tu ROM"),
         resumen=dict(
             en="make sprites draws the 64 sprite drawings and a GIF per animation; make musica runs the ROM's sound "
                "engine on an emulated SN76489 and saves the 28 pieces as MP3. Neither is published: they are made on "
                "your machine. Also fixed: what looked like a muzzle flash is the document in the agent's hand, with a "
                "flashing 500 above.",
             es="make sprites pinta los 64 dibujos de sprite y un GIF por animaci&oacute;n; make musica ejecuta el motor "
                "de sonido de la ROM con un SN76489 emulado y guarda las 28 piezas en MP3. No se publica nada: sale en tu "
                "m&aacute;quina. Y corregido: lo que parec&iacute;a el fogonazo del arma es el documento en la mano del "
                "agente, con un 500 parpadeando encima.")),
    dict(id="pitfall-paginas", clave="pitfall",
         clase="actualiza", fecha="2026-11-26T13:30:28+01:00",
         titulo=dict(en="Pitfall!: the web in three blocks",
                     es="Pitfall!: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="3dgolf-paginas", clave="3dgolf",
         clase="actualiza", fecha="2026-11-26T13:30:24+01:00",
         titulo=dict(en="3D Golf Simulation: the web in three blocks",
                     es="3D Golf Simulation: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="mahjong-paginas", clave="mahjong",
         clase="actualiza", fecha="2026-11-26T13:30:17+01:00",
         titulo=dict(en="Konami's Mahjong: the web in three blocks",
                     es="Konami's Mahjong: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="elevatoraction-sg-publicado", clave="elevatoraction-sg",
         clase="nuevo", fecha="2026-11-26T13:27:20+01:00",
         enlace="https://antxiko.github.io/ElevatorAction-SG1000-disassembly/",
         titulo=dict(en="Elevator Action for the SG-1000: the commented disassembly",
                     es="Elevator Action de SG-1000: el desensamblado comentado"),
         resumen=dict(
             en="Sega's 1985 cartridge, reassembled byte for byte and commented to 46.2%. Measured against the MSX "
                "version, it shares almost no code: Sega rewrote it. Fifteen buildings painted from the ROM, nine kinds "
                "of enemy with their rules, keyboard support and a jr that should have been a jr z.",
             es="El cartucho de Sega de 1985, reensamblado byte a byte y comentado al 46,2 %. Medido contra el de MSX, "
                "casi no comparten código: Sega lo reescribió. Quince edificios pintados desde la ROM, nueve clases de "
                "enemigo con sus reglas, teclado y un jr que debía ser jr z.")),
    dict(id="yiearkungfu-paginas", clave="yiearkungfu",
         clase="actualiza", fecha="2026-11-26T13:24:42+01:00",
         titulo=dict(en="Yie Ar Kung-Fu: the web in three blocks",
                     es="Yie Ar Kung-Fu: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="twinbee-paginas", clave="twinbee",
         clase="actualiza", fecha="2026-11-26T13:24:38+01:00",
         titulo=dict(en="Twin Bee: the web in three blocks",
                     es="Twin Bee: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="knightmare-paginas", clave="knightmare",
         clase="actualiza", fecha="2026-11-26T13:24:34+01:00",
         titulo=dict(en="Knightmare: the web in three blocks",
                     es="Knightmare: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="boxing-paginas", clave="boxing",
         clase="actualiza", fecha="2026-11-26T13:24:31+01:00",
         titulo=dict(en="Konami's Boxing: the web in three blocks",
                     es="Konami's Boxing: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="antarctic-paginas", clave="antarctic",
         clase="actualiza", fecha="2026-11-26T13:20:16+01:00",
         titulo=dict(en="Antarctic Adventure: the web in three blocks",
                     es="Antarctic Adventure: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="goonies-paginas", clave="goonies",
         clase="actualiza", fecha="2026-11-26T13:20:13+01:00",
         titulo=dict(en="The Goonies: the web in three blocks",
                     es="The Goonies: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="supercobra-paginas", clave="supercobra",
         clase="actualiza", fecha="2026-11-26T13:20:09+01:00",
         titulo=dict(en="Super Cobra: the web in three blocks",
                     es="Super Cobra: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="cabbagepatch-paginas", clave="cabbagepatch",
         clase="actualiza", fecha="2026-11-26T13:20:04+01:00",
         titulo=dict(en="Cabbage Patch Kids: the web in three blocks",
                     es="Cabbage Patch Kids: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="kingkong2-paginas", clave="kingkong2",
         clase="actualiza", fecha="2026-11-26T13:20:01+01:00",
         titulo=dict(en="King Kong 2: Yomigaeru Densetsu: the web in three blocks",
                     es="King Kong 2: Yomigaeru Densetsu: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="demonia-paginas", clave="demonia",
         clase="actualiza", fecha="2026-11-26T13:19:57+01:00",
         titulo=dict(en="Demonia: the web in three blocks",
                     es="Demonia: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="pingpong-paginas", clave="pingpong",
         clase="actualiza", fecha="2026-11-26T13:05:48+01:00",
         titulo=dict(en="Konami's Ping Pong: the web in three blocks",
                     es="Konami's Ping Pong: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="yiearkungfu2-paginas", clave="yiearkungfu2",
         clase="actualiza", fecha="2026-11-26T13:05:44+01:00",
         titulo=dict(en="Yie Ar Kung-Fu II: the web in three blocks",
                     es="Yie Ar Kung-Fu II: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="trailblazer-paginas", clave="trailblazer",
         clase="actualiza", fecha="2026-11-26T13:05:40+01:00",
         titulo=dict(en="Trailblazer: the web in three blocks",
                     es="Trailblazer: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="timepilot-paginas", clave="timepilot",
         clase="actualiza", fecha="2026-11-26T13:05:21+01:00",
         titulo=dict(en="Time Pilot: the web in three blocks",
                     es="Time Pilot: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="pippols-paginas", clave="pippols",
         clase="actualiza", fecha="2026-11-26T13:05:18+01:00",
         titulo=dict(en="Pippols: the web in three blocks",
                     es="Pippols: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="monkey-paginas", clave="monkey",
         clase="actualiza", fecha="2026-11-26T13:05:15+01:00",
         titulo=dict(en="Monkey Academy: the web in three blocks",
                     es="Monkey Academy: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="frogger-paginas", clave="frogger",
         clase="actualiza", fecha="2026-11-26T13:05:12+01:00",
         titulo=dict(en="Frogger: the web in three blocks",
                     es="Frogger: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="billiards-paginas", clave="billiards",
         clase="actualiza", fecha="2026-11-26T13:05:09+01:00",
         titulo=dict(en="Konami's Billiards: the web in three blocks",
                     es="Konami's Billiards: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="athletic-paginas", clave="athletic",
         clase="actualiza", fecha="2026-11-26T13:05:06+01:00",
         titulo=dict(en="Athletic Land: the web in three blocks",
                     es="Athletic Land: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="roadfighter-paginas", clave="roadfighter",
         clase="actualiza", fecha="2026-11-26T13:02:30+01:00",
         titulo=dict(en="Road Fighter: the web in three blocks",
                     es="Road Fighter: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="descubrimiento-paginas", clave="descubrimiento",
         clase="actualiza", fecha="2026-11-26T13:02:16+01:00",
         titulo=dict(en="El Descubrimiento de America: the web in three blocks",
                     es="El Descubrimiento de America: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="vampirekiller-paginas", clave="vampirekiller",
         clase="actualiza", fecha="2026-11-26T12:58:15+01:00",
         titulo=dict(en="Vampire Killer: the web in three blocks",
                     es="Vampire Killer: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="usas-paginas", clave="usas",
         clase="actualiza", fecha="2026-11-26T12:58:12+01:00",
         titulo=dict(en="The Treasure of Usas: the web in three blocks",
                     es="The Treasure of Usas: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="tennis-paginas", clave="tennis",
         clase="actualiza", fecha="2026-11-26T12:58:09+01:00",
         titulo=dict(en="Konami's Tennis: the web in three blocks",
                     es="Konami's Tennis: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="synthesizer-paginas", clave="synthesizer",
         clase="actualiza", fecha="2026-11-26T12:58:04+01:00",
         titulo=dict(en="Konami's Synthesizer: the web in three blocks",
                     es="Konami's Synthesizer: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="soccer-paginas", clave="soccer",
         clase="actualiza", fecha="2026-11-26T12:58:00+01:00",
         titulo=dict(en="Konami's Soccer: the web in three blocks",
                     es="Konami's Soccer: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="skyjaguar-paginas", clave="skyjaguar",
         clase="actualiza", fecha="2026-11-26T12:57:44+01:00",
         titulo=dict(en="Sky Jaguar: the web in three blocks",
                     es="Sky Jaguar: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="shalom-paginas", clave="shalom",
         clase="actualiza", fecha="2026-11-26T12:57:37+01:00",
         titulo=dict(en="Shalom: Knightmare III: the web in three blocks",
                     es="Shalom: Knightmare III: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="rastan-paginas", clave="rastan",
         clase="actualiza", fecha="2026-11-26T12:57:33+01:00",
         titulo=dict(en="Rastan Saga: the web in three blocks",
                     es="Rastan Saga: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="qbert-paginas", clave="qbert",
         clase="actualiza", fecha="2026-11-26T12:57:19+01:00",
         titulo=dict(en="Q*bert: the web in three blocks",
                     es="Q*bert: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="pennantrace-paginas", clave="pennantrace",
         clase="actualiza", fecha="2026-11-26T12:57:15+01:00",
         titulo=dict(en="The Pro Yakyuu Gekitotsu Pennant Race: the web in three blocks",
                     es="The Pro Yakyuu Gekitotsu Pennant Race: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="penguinadventure-paginas", clave="penguinadventure",
         clase="actualiza", fecha="2026-11-26T12:57:12+01:00",
         titulo=dict(en="Penguin Adventure: the web in three blocks",
                     es="Penguin Adventure: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="nemesis-paginas", clave="nemesis",
         clase="actualiza", fecha="2026-11-26T12:56:52+01:00",
         titulo=dict(en="Nemesis / Gradius: the web in three blocks",
                     es="Nemesis / Gradius: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="nemesis2-paginas", clave="nemesis2",
         clase="actualiza", fecha="2026-11-26T12:56:49+01:00",
         titulo=dict(en="Nemesis 2: the web in three blocks",
                     es="Nemesis 2: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="mopiranger-paginas", clave="mopiranger",
         clase="actualiza", fecha="2026-11-26T12:56:45+01:00",
         titulo=dict(en="Mopi Ranger: the web in three blocks",
                     es="Mopi Ranger: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="metalgear-paginas", clave="metalgear",
         clase="actualiza", fecha="2026-11-26T12:56:42+01:00",
         titulo=dict(en="Metal Gear: the web in three blocks",
                     es="Metal Gear: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="magicaltree-paginas", clave="magicaltree",
         clase="actualiza", fecha="2026-11-26T12:56:39+01:00",
         titulo=dict(en="Magical Tree: the web in three blocks",
                     es="Magical Tree: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="hypersports3-paginas", clave="hypersports3",
         clase="actualiza", fecha="2026-11-26T12:56:35+01:00",
         titulo=dict(en="Hyper Sports 3: the web in three blocks",
                     es="Hyper Sports 3: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="hypersports2-paginas", clave="hypersports2",
         clase="actualiza", fecha="2026-11-26T12:43:59+01:00",
         titulo=dict(en="Hyper Sports 2: the web in three blocks",
                     es="Hyper Sports 2: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="hypersports1-paginas", clave="hypersports1",
         clase="actualiza", fecha="2026-11-26T12:43:56+01:00",
         titulo=dict(en="Hyper Sports 1: the web in three blocks",
                     es="Hyper Sports 1: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="hyperrally-paginas", clave="hyperrally",
         clase="actualiza", fecha="2026-11-26T12:43:52+01:00",
         titulo=dict(en="Hyper Rally: the web in three blocks",
                     es="Hyper Rally: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="hyperolympic2-paginas", clave="hyperolympic2",
         clase="actualiza", fecha="2026-11-26T12:43:49+01:00",
         titulo=dict(en="Hyper Olympic 2: the web in three blocks",
                     es="Hyper Olympic 2: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="hyperolympic1-paginas", clave="hyperolympic1",
         clase="actualiza", fecha="2026-11-26T12:43:41+01:00",
         titulo=dict(en="Hyper Olympic 1: the web in three blocks",
                     es="Hyper Olympic 1: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="holeinone-paginas", clave="holeinone",
         clase="actualiza", fecha="2026-11-26T12:43:37+01:00",
         titulo=dict(en="Hole in One: the web in three blocks",
                     es="Hole in One: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="holeinonepro-paginas", clave="holeinonepro",
         clase="actualiza", fecha="2026-11-26T12:43:34+01:00",
         titulo=dict(en="Hole in One Professional: the web in three blocks",
                     es="Hole in One Professional: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="hinotori-paginas", clave="hinotori",
         clase="actualiza", fecha="2026-11-26T12:38:03+01:00",
         titulo=dict(en="Hinotori: the web in three blocks",
                     es="Hinotori: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="golf-paginas", clave="golf",
         clase="actualiza", fecha="2026-11-26T12:37:55+01:00",
         titulo=dict(en="Konami's Golf: the web in three blocks",
                     es="Konami's Golf: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="goemon-paginas", clave="goemon",
         clase="actualiza", fecha="2026-11-26T12:37:38+01:00",
         titulo=dict(en="Ganbare Goemon!: the web in three blocks",
                     es="Ganbare Goemon!: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="gamemaster2-paginas", clave="gamemaster2",
         clase="actualiza", fecha="2026-11-26T12:37:34+01:00",
         titulo=dict(en="Konami's Game Master 2: the web in three blocks",
                     es="Konami's Game Master 2: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="gamemaster-paginas", clave="gamemaster",
         clase="actualiza", fecha="2026-11-26T12:37:30+01:00",
         titulo=dict(en="Konami's Game Master: the web in three blocks",
                     es="Konami's Game Master: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="elevatoraction-publicado", clave="elevatoraction",
         clase="nuevo", fecha="2026-11-26T12:31:21+01:00",
         enlace="https://antxiko.github.io/ElevatorAction-disassembly/",
         titulo=dict(en="Elevator Action: the commented disassembly",
                     es="Elevator Action: el desensamblado comentado"),
         resumen=dict(
             en="Taito's 1985 cartridge, reassembled byte for byte and commented to 49.9%. The building comes "
                "from running the ROM and is checked against openMSX tile by tile; the red doors and the lift "
                "down to the car are drawn by lot each round; a bug leaves the falling lamp two bytes off for "
                "the whole of round 1; and the cartridge carries a copy of an MSX's memory, function keys and all.",
             es="El cartucho de Taito de 1985, reensamblado byte a byte y comentado al 49,9 %. El edificio sale "
                "de ejecutar la ROM y está cotejado con openMSX tile a tile; las puertas rojas y el ascensor que "
                "baja al coche se sortean en cada ronda; un fallo deja la lámpara que cae corrida dos bytes "
                "durante toda la ronda 1; y el cartucho lleva una copia de la memoria de un MSX, teclas de "
                "función incluidas.")),
    dict(id="circus-paginas", clave="circus",
         clase="actualiza", fecha="2026-11-26T12:30:12+01:00",
         titulo=dict(en="Circus Charlie: the web in three blocks",
                     es="Circus Charlie: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="dunkshot-paginas", clave="dunkshot",
         clase="actualiza", fecha="2026-11-26T12:26:58+01:00",
         titulo=dict(en="Dunk Shot: the web in three blocks",
                     es="Dunk Shot: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="comicbakery-paginas", clave="comicbakery",
         clase="actualiza", fecha="2026-11-26T12:26:44+01:00",
         titulo=dict(en="Comic Bakery: the web in three blocks",
                     es="Comic Bakery: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="casioworldopen-paginas", clave="casioworldopen",
         clase="actualiza", fecha="2026-11-26T12:26:39+01:00",
         titulo=dict(en="Casio World Open: the web in three blocks",
                     es="Casio World Open: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="bomberman-paginas", clave="bomberman",
         clase="actualiza", fecha="2026-11-26T12:26:24+01:00",
         titulo=dict(en="Bomber Man: the web in three blocks",
                     es="Bomber Man: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="baseball-paginas", clave="baseball",
         clase="actualiza", fecha="2026-11-26T12:17:39+01:00",
         titulo=dict(en="Konami's Baseball: the web in three blocks",
                     es="Konami's Baseball: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game, then the curiosities "
                "and at the end what is under the hood. The pictures that were on "
                "the home page have their own page, and the home page keeps the "
                "numbers and the list of pages. The old addresses lead to the new "
                "pages.",
             es="Las páginas se reordenan: primero el juego, después las "
                "curiosidades y al final lo de por dentro. Las imágenes que "
                "estaban en la portada tienen ya su página, y la portada se "
                "queda con las cifras y la lista de páginas. Las direcciones "
                "de antes llevan a las páginas nuevas.")),
    dict(id="temptations-paginas", clave="temptations",
         clase="actualiza", fecha="2026-11-26T11:59:14+01:00",
         titulo=dict(en="Temptations: the web in three blocks",
                     es="Temptations: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game and its 29 screens, then "
                "the curiosities and the bugs, and at the end what is under the hood "
                "(getting started, the tape, the code and how it was done) and the "
                "tools. The home page keeps the numbers and the list of pages. The "
                "old addresses lead to the new pages.",
             es="Las páginas se reordenan: primero el juego y sus 29 pantallas, "
                "después las curiosidades y los bugs, y al final lo de por dentro "
                "(empezar, la cinta, el código y cómo se hizo) y las herramientas. La "
                "portada se queda con las cifras y la lista de páginas. Las "
                "direcciones de antes llevan a las páginas nuevas.")),
    dict(id="kingsvalley-paginas", clave="kingsvalley",
         clase="actualiza", fecha="2026-11-26T11:51:19+01:00",
         titulo=dict(en="King's Valley: the web in three blocks",
                     es="King's Valley: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game (the pyramids, the "
                "explorer, the mummies and the trap walls, the screens and the "
                "music), then the curiosities and at the end what is under the hood. "
                "The pictures that were on the home page now have their own pages, "
                "and the home page keeps the numbers and the list of pages. The old "
                "addresses lead to the new pages.",
             es="Las páginas se reordenan: primero el juego (las pirámides, el "
                "explorador, las momias y los muros trampa, las pantallas y la "
                "música), después las curiosidades y al final lo de por dentro. Las "
                "imágenes que estaban en la portada tienen ya sus páginas, y la "
                "portada se queda con las cifras y la lista de páginas. Las "
                "direcciones de antes llevan a las páginas nuevas.")),
    dict(id="galious-paginas", clave="galious",
         clase="actualiza", fecha="2026-11-26T11:46:46+01:00",
         titulo=dict(en="The Maze of Galious: the web in three blocks",
                     es="The Maze of Galious: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game (the castle and the "
                "worlds, Popolon and Aphrodite, the enemies, the bosses, the items "
                "and the shops, and the music), then the curiosities and at the end "
                "what is under the hood. The home page keeps the numbers and the "
                "list of pages. The old addresses lead to the new pages.",
             es="Las páginas se reordenan: primero el juego (el castillo y los "
                "mundos, Popolon y Afrodita, los enemigos, los jefes, los objetos y "
                "las tiendas, y la música), después las curiosidades y al final lo "
                "de por dentro. La portada se queda con las cifras y la lista de "
                "páginas. Las direcciones de antes llevan a las páginas nuevas.")),
    dict(id="warinmiddleearth-cartucho-mejorado-rom", clave="warinmiddleearth-patch",
         clase="actualiza", fecha="2026-11-15T22:00:00+01:00",
         enlace="https://antxiko.github.io/WarinMiddleEarth-MSX-Patch/",
         titulo=dict(en="War in Middle Earth: the enhanced cartridge, as a patch that gives the ROM",
                     es="War in Middle Earth: el cartucho mejorado, con un parche que da la ROM"),
         resumen=dict(
             en="The game is silent on tape; the enhanced cartridge now plays three songs by "
                "Araubi (menu, map and battles; the M key mutes them), has three new pictures "
                "for start-up, victory and defeat, spells six place names in full and no longer "
                "draws the overview map striped. Download war_cartucho.bps from the site and apply "
                "it with RomPatcher.js or Floating IPS to your own tape: you get the 64 KB ROM. "
                "The site is reordered too, with the download at hand on every page.",
             es="El juego es mudo en cinta; el cartucho mejorado toca ahora tres canciones de "
                "Araubi (menú, mapa y batallas; la tecla M las calla), tiene tres ilustraciones "
                "nuevas para el arranque, la victoria y la derrota, escribe enteros seis nombres de "
                "lugar y ya no dibuja rayado el mapa general. Descarga war_cartucho.bps de la web y "
                "aplícalo con RomPatcher.js o Floating IPS a tu propia cinta: sale la ROM de 64 KB. "
                "La web, además, ordenada y con la descarga a mano en todas las páginas.")),
    dict(id="pooyan-arcade", clase="nuevo", clave="pooyan-arcade",
         fecha="2026-11-15T21:00:00+01:00",
         titulo=dict(en="Pooyan with the arcade graphics: a work-in-progress MSX2 patch",
                     es="Pooyan con los gráficos de la recreativa: un parche para MSX2, en curso"),
         resumen=dict(
             en="The MSX Pooyan (Konami and Hudson Soft, 1985) on an MSX2 with the graphics of the "
                "1982 arcade machine: sprites in pairs for three colours per line, the arcade's tiles, "
                "logo and palette, and its strawberry bonus stage. Work in progress; an IPS for your "
                "own dump, no ROM distributed.",
             es="El Pooyan de MSX (Konami y Hudson Soft, 1985) en un MSX2 con los gráficos de la "
                "recreativa de 1982: sprites en parejas para tres colores por línea, las casillas, el "
                "logotipo y la paleta de la recreativa, y su bonus de las fresas. Trabajo en curso; un "
                "IPS para tu propio volcado, no se distribuye ninguna ROM.")),
    dict(id="twinbee-enhanced", clase="nuevo", clave="twinbee-enhanced",
         fecha="2026-11-15T20:00:00+01:00",
         titulo=dict(en="Twin Bee Enhanced: the MSX2 patch with Guantxip's graphics and SCC music",
                     es="Twin Bee Enhanced: el parche para MSX2 con los gráficos de Guantxip y música SCC"),
         resumen=dict(
             en="Konami's Twin Bee (1986) on MSX2: pixel scroll on a bitmap screen, the five stages "
                "and their bosses with Guantxip's graphics, three colours per sprite line, the SCC "
                "music of the Konami Game Collection and a pause with the scoreboard. An IPS for "
                "your own dump; no ROM distributed.",
             es="El Twin Bee de Konami (1986) en MSX2: scroll al píxel sobre un mapa de bits, las cinco "
                "fases y sus jefes con los gráficos de Guantxip, tres colores por línea de sprite, la "
                "música SCC de la Konami Game Collection y una pausa con el marcador. Un IPS para tu "
                "propio volcado; no se distribuye ninguna ROM.")),
    dict(id="snatcher", clase="nuevo", clave="snatcher",
         fecha="2026-11-15T19:00:00+01:00",
         titulo=dict(en="Snatcher, taken apart: three disks, and a new section for Konami on disk",
                     es="Snatcher, desmontado: tres disquetes, y una sección nueva para los disquetes de Konami"),
         resumen=dict(
             en="Konami's cyberpunk adventure for MSX2 (1988): its 4,320 sectors with their owners "
                "and the three disks rebuilt byte for byte. A map of the 251 scenes of the script "
                "(spoilers!), 154 pictures painted by the engine, 45 tunes played by its own driver "
                "and the debugger Konami left on disk 1. Uranai Sensation moves to the new section.",
             es="La aventura ciberpunk de Konami para MSX2 (1988): sus 4.320 sectores con su dueño "
                "y los tres discos rehechos byte a byte. Un mapa de las 251 escenas del guion (¡con "
                "destripes!), 154 dibujos pintados por el motor, 45 músicas tocadas por su controlador "
                "y el depurador que Konami se dejó en el disco 1. Uranai Sensation pasa a la sección nueva.")),
    dict(id="uranaisensation", clase="nuevo", clave="uranaisensation",
         fecha="2026-11-15T18:00:00+01:00",
         titulo=dict(en="Konami's Uranai Sensation, taken apart: the first disk",
                     es="Konami's Uranai Sensation, desmontado: el primer disquete"),
         resumen=dict(
             en="Konami's fortune teller for MSX2 (1988), the first disk in the series: every "
                "one of its 1,440 sectors with its owner and the disk rebuilt byte for byte. "
                "The screens painted by running the disk, the texts translated, how the "
                "blood-type percentage is worked out and where the omikuji's luck comes from.",
             es="El adivino de Konami para MSX2 (1988), el primer disquete de la serie: sus "
                "1.440 sectores, cada uno con su dueño, y el disco rehecho byte a byte. Las "
                "pantallas pintadas ejecutando el disco, los textos traducidos, cómo se "
                "calcula el porcentaje del grupo sanguíneo y de dónde sale la suerte de la omikuji.")),
    dict(id="youkaiyashiki-jefes-final", clase="actualiza", clave="youkaiyashiki",
         fecha="2026-11-15T17:00:00+01:00",
         enlace="https://antxiko.github.io/YoukaiYashiki-disassembly/THE-PLACES.html",
         titulo=dict(en='Youkai Yashiki: the bosses, the ending and the yokai type by type',
                     es='Youkai Yashiki: los jefes, el final y los yokai tipo a tipo'),
         resumen=dict(
             en='The five events painted by running the game, each with its GIF; the girl of the ending; the 23 enemy types checked over 35,966 frames. Two new bugs. Thanks to Nestor Sancho.',
             es='Los cinco sucesos pintados ejecutando el juego, cada uno con su GIF; la chica del final; los 23 tipos de enemigo cotejados en 35.966 cuadros. Dos fallos nuevos. Gracias a Nestor Sancho.')),
    dict(id="youkaiyashiki-dibujos", clase="actualiza", clave="youkaiyashiki",
         fecha="2026-11-15T16:00:00+01:00",
         enlace="https://antxiko.github.io/YoukaiYashiki-disassembly/THE-SPRITES.html",
         titulo=dict(en='Youkai Yashiki: the 64 sprite drawings',
                     es='Youkai Yashiki: los 64 dibujos de los sprites'),
         resumen=dict(
             en='Every drawing in the sprite table with the code that sets it; 0x90 is the only unused one. The pause, recorded. Thanks to Nestor Sancho.',
             es='Cada dibujo de la tabla de sprites con el codigo que lo pone; el 0x90 es el unico sin uso. La pausa, grabada. Gracias a Nestor Sancho.')),
    dict(id="eaglefighter-repostaje", clase="actualiza", clave="eaglefighter",
         fecha="2026-11-15T15:00:00+01:00",
         enlace="https://antxiko.github.io/EagleFighter-disassembly/THE-GAME.html",
         titulo=dict(en='Eagle Fighter: the in-flight refuelling',
                     es='Eagle Fighter: el repostaje en vuelo'),
         resumen=dict(
             en='The tanker that only comes from stage 3, forced in openMSX: it comes down, four warnings, the plane hooks on and fills up.',
             es='La cisterna que solo sale desde la fase 3, forzada en openMSX: baja, cuatro avisos, el avion se engancha y llena el deposito.')),
    dict(id="pachinkoufo-tragaperras", clase="actualiza", clave="pachinkoufo",
         fecha="2026-11-15T14:00:00+01:00",
         enlace="https://antxiko.github.io/PachinkoUFO-disassembly/THE-MACHINES.html",
         titulo=dict(en='Pachinko UFO: the slot machine spinning',
                     es='Pachinko UFO: la tragaperras girando'),
         resumen=dict(
             en='The slot machine of the board, forced in openMSX, spins in a GIF: three digits, 0, 5 and 5, and no prize.',
             es='La tragaperras del tablero, forzada en openMSX, gira en un GIF: tres cifras, 0, 5 y 5, y sin premio.')),
    dict(id="excitingjockey-pistas", clase="actualiza", clave="excitingjockey",
         fecha="2026-11-15T13:00:00+01:00",
         enlace="https://antxiko.github.io/ExcitingJockey-disassembly/THE-RACES.html",
         titulo=dict(en='Exciting Jockey: the nine whole tracks',
                     es='Exciting Jockey: las nueve pistas enteras'),
         resumen=dict(
             en='Every race from the start to the finish, 1,200 to 3,600 metres, built by running the ROM column by column the way the track scrolls, with its bushes, signs, fences and water jumps.',
             es='Cada carrera de la salida a la meta, de 1.200 a 3.600 metros, montada ejecutando la ROM columna a columna como corre la pista, con sus arbustos, carteles, vallas y r&iacute;as.')),
    dict(id="iceworld-mapas", clase="actualiza", clave="iceworld",
         fecha="2026-11-15T12:00:00+01:00",
         enlace="https://antxiko.github.io/IceWorld-disassembly/THE-STAGES.html",
         titulo=dict(en='Ice World: the 52 maps',
                     es='Ice World: los 52 mapas'),
         resumen=dict(
             en='Every maze the game counts, built by running the ROM the way each stage starts, and checked against the seven recorded stages: all identical.',
             es='Todos los laberintos que cuenta el juego, montados ejecutando la ROM como empieza cada fase, y cotejados con las siete fases grabadas: todas iguales.')),
    dict(id="eaglefighter-fases", clase="actualiza", clave="eaglefighter",
         fecha="2026-11-15T11:00:00+01:00",
         enlace="https://antxiko.github.io/EagleFighter-disassembly/THE-STAGES.html",
         titulo=dict(en='Eagle Fighter: the sixteen stage screens',
                     es='Eagle Fighter: las diecis&eacute;is pantallas de fase'),
         resumen=dict(
             en='The screen every stage starts with, built by running the ROM: the game has no map, and what changes is the ground colour and the horizon, which repeat every eight stages. Checked against the two recorded stages.',
             es='La pantalla con la que empieza cada fase, montada ejecutando la ROM: el juego no tiene mapa, y lo que cambia es el color del suelo y el horizonte, que se repiten cada ocho fases. Cotejada con las dos fases grabadas.')),
    dict(id="exoidezarea5-mapa", clase="actualiza", clave="exoidezarea5",
         fecha="2026-11-15T10:00:00+01:00",
         enlace="https://antxiko.github.io/ExoideZArea5-disassembly/THE-STAGES.html",
         titulo=dict(en='Exoide-Z Area 5: the whole map',
                     es='Exoide-Z Area 5: el mapa entero'),
         resumen=dict(
             en='The whole trip, all 81 positions, built by running the ROM in order on the same machine, with every change of tiles, and checked against the recording that goes through them all.',
             es='El viaje entero, las 81 posiciones, montado ejecutando la ROM en orden sobre la misma m&aacute;quina, con cada cambio de casillas, y cotejado con la grabaci&oacute;n que pasa por todas.')),
    dict(id="issunboushi-mapas", clase="actualiza", clave="issunboushi",
         fecha="2026-11-15T09:00:00+01:00",
         enlace="https://antxiko.github.io/IssunBoushi-disassembly/THE-SCENES.html",
         titulo=dict(en='Issun-boushi no Donnamondai: the maps of the five scenes',
                     es='Issun-boushi no Donnamondai: los mapas de las cinco escenas'),
         resumen=dict(
             en='Each scene whole: the river as the game scrolls it (every row reversed) and the land where the oni waits, built by running the ROM and checked against the recordings.',
             es='Cada escena entera: el r&iacute;o tal como lo corre el juego (cada fila al rev&eacute;s) y la tierra donde espera el oni, montados ejecutando la ROM y cotejados con las grabaciones.')),
    dict(id="youkaiyashiki-planos", clase="actualiza", clave="youkaiyashiki",
         fecha="2026-11-14T23:00:00+01:00",
         enlace="https://antxiko.github.io/YoukaiYashiki-disassembly/THE-PLACES.html",
         titulo=dict(en='Youkai Yashiki: the plans of the places',
                     es='Youkai Yashiki: los planos de los lugares'),
         resumen=dict(
             en='Every screen of every place in its spot on the plan, built by running the ROM, including a sixth place reached by five doors that no recording had visited, and four screens that are on no plan.',
             es='Todas las pantallas de cada lugar en su sitio del plano, montadas ejecutando la ROM, con un sexto lugar al que llevan cinco puertas y que ninguna grabaci&oacute;n hab&iacute;a visitado, y cuatro pantallas que no est&aacute;n en ning&uacute;n plano.')),
    dict(id="sealofhades-mapas", clase="actualiza", clave="sealofhades",
         fecha="2026-11-14T22:00:00+01:00",
         enlace="https://antxiko.github.io/SealOfHades-disassembly/THE-SCENES.html",
         titulo=dict(en='The Seal of Hades: the maps of the six scenes',
                     es='The Seal of Hades: los mapas de las seis escenas'),
         resumen=dict(
             en='The eleven screens of every scene, bottom to top, built by running the ROM with each screen tile set, and checked against the recording through the scrolling window.',
             es='Las once pantallas de cada escena, de abajo arriba, montadas ejecutando la ROM con el juego de casillas de cada pantalla, y cotejadas con la grabaci&oacute;n a trav&eacute;s de la ventana que corre.')),
    dict(id="igamangetsu-mapas", clase="actualiza", clave="igamangetsu",
         fecha="2026-11-14T21:00:00+01:00",
         enlace="https://antxiko.github.io/IgaNinpouchouMangetsujou-disassembly/THE-STAGES.html",
         titulo=dict(en='Iga Ninpouchou Mangetsu-jou: the maps of the seven stages',
                     es='Iga Ninpouchou Mangetsu-jou: los mapas de las siete fases'),
         resumen=dict(
             en='The bridge, the courtyard, the four castle floors and the boss tower, every screen built by running the ROM and checked against the recording: 9,255 of 10,958 aligned frames come out identical.',
             es='El puente, el patio, los cuatro pisos del castillo y la torre del jefe, cada pantalla montada ejecutando la ROM y cotejada con la grabaci&oacute;n: 9.255 de 10.958 cuadros alineados salen iguales.')),
    dict(id="moai-mapas", clase="actualiza", clave="moai",
         fecha="2026-11-14T20:00:00+01:00",
         enlace="https://antxiko.github.io/MoaiNoHihou-disassembly/THE-STAGES.html",
         titulo=dict(en='Moai no Hihou: the maps of the 32 stages',
                     es='Moai no Hihou: los mapas de las 32 fases'),
         resumen=dict(
             en='All 32 stages whole, built by running the ROM the way the game builds them when the view scrolls, and checked against the recording: half of the recorded frames come out identical tile for tile.',
             es='Las 32 fases enteras, montadas ejecutando la ROM como las monta el juego al mover la vista, y cotejadas con la grabaci&oacute;n: la mitad de los cuadros grabados salen iguales casilla a casilla.')),
    dict(id="koneko-mapas", clase="actualiza", clave="koneko",
         fecha="2026-11-14T19:00:00+01:00",
         enlace="https://antxiko.github.io/KonekoNoDaibouken-disassembly/THE-STAGES.html",
         titulo=dict(en='Koneko no Daibouken: the maps of the 18 stages',
                     es='Koneko no Daibouken: los mapas de las 18 fases'),
         resumen=dict(
             en='Every screen of every stage, built by running the ROM with the tiles of its scene, in three maps (one per town), checked against the recorded screens.',
             es='Todas las pantallas de todas las fases, montadas ejecutando la ROM con las casillas de su escena, en tres mapas (uno por pueblo), cotejados con las pantallas grabadas.')),
    dict(id="gameland-textos", clase="actualiza", clave="gameland",
         fecha="2026-11-14T18:00:00+01:00",
         enlace="https://antxiko.github.io/GameLand-disassembly/THE-TEXTS.html",
         titulo=dict(en='Game Land: the texts',
                     es='Game Land: los textos'),
         resumen=dict(
             en='A new page with the 51 menus, 47 messages and the labels of the program, taken straight from the ROM and translated; the arrows in the menus turn out to be the cartridge own drawings.',
             es='Una p&aacute;gina nueva con los 51 men&uacute;s, los 47 avisos y los r&oacute;tulos del programa, sacados directamente de la ROM y traducidos; las flechas de los men&uacute;s resultan ser dibujos del propio cartucho.')),
    dict(id="issunboushi-textos", clase="actualiza", clave="issunboushi",
         fecha="2026-11-14T17:00:00+01:00",
         enlace="https://antxiko.github.io/IssunBoushi-disassembly/THE-TEXTS.html",
         titulo=dict(en='Issun-boushi no Donnamondai: the texts',
                     es='Issun-boushi no Donnamondai: los textos'),
         resumen=dict(
             en='A new page with every text in the ROM, where the code writes it and its translation, from the CASIO intro to どんなもんだい in the ending.',
             es='Una p&aacute;gina nueva con todos los textos de la ROM, d&oacute;nde los escribe el c&oacute;digo y su traducci&oacute;n, de la presentaci&oacute;n de CASIO al どんなもんだい del final.')),
    dict(id="casioworldopen-swing", clase="actualiza", clave="casioworldopen",
         fecha="2026-11-14T16:00:00+01:00",
         enlace="https://antxiko.github.io/CasioWorldOpen-disassembly/THE-3D-VIEW.html",
         titulo=dict(en='Casio World Open: the swing, played',
                     es='Casio World Open: el swing, jugado'),
         resumen=dict(
             en='The golfer swing recorded in openMSX: the frame changes every 8 frames, and the top of the backswing only shows if the power goes past 0x40. Two GIFs on the front page, every recorded frame checked against the pieces the ROM gives for it.',
             es='El swing del golfista grabado en openMSX: el fotograma cambia cada 8 cuadros, y el de arriba del todo solo sale si la fuerza pasa de 0x40. Dos GIF en la portada, cada cuadro grabado cotejado con las piezas que da la ROM.')),
    dict(id="koneko-escondidas", clase="actualiza", clave="koneko",
         fecha="2026-11-14T15:00:00+01:00",
         enlace="https://antxiko.github.io/KonekoNoDaibouken-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Koneko no Daibouken: the hidden screens, played',
                     es='Koneko no Daibouken: las pantallas escondidas, jugadas'),
         resumen=dict(
             en='The two screens behind the goal house, now in openMSX: a hook on the screen change sends the kitten past the house on 2-2 and 3-3, and the game scrolls in the log in the meadow and the waterfall with their enemies. Two new GIFs, checked against the screens built from the ROM.',
             es='Las dos pantallas de detr&aacute;s de la casita de la meta, ahora en openMSX: un gancho en el cambio de pantalla manda al gatito m&aacute;s all&aacute; de la casita en la 2-2 y la 3-3, y el juego mete el tronco del prado y la cascada con sus enemigos. Dos GIF nuevos, cotejados con las pantallas montadas desde la ROM.')),
    dict(id="gameland-fallos", clase="actualiza", clave="gameland",
         fecha="2026-11-14T14:00:00+01:00",
         enlace="https://antxiko.github.io/GameLand-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Game Land: secrets and bugs',
                     es='Game Land: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: HOME and the second cartridge, the tablet, how the keyboard is read, the score of the games made with it that goes back to zero past 999,990, and the extra lives run and checked.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: HOME y el segundo cartucho, la tableta, c&oacute;mo se lee el teclado, los puntos de los juegos hechos con &eacute;l que vuelven a cero pasados los 999.990, y las vidas de m&aacute;s ejecutadas y comprobadas.')),
    dict(id="issunboushi-fallos", clase="actualiza", clave="issunboushi",
         fecha="2026-11-14T13:00:00+01:00",
         enlace="https://antxiko.github.io/IssunBoushi-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Issun-boushi no Donnamondai: secrets and bugs',
                     es='Issun-boushi no Donnamondai: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: TAB and CAPS, the demo that plays the cartridge header, a high score that is overwritten with the wrapped score past 9,999,990 so both drop to zero, the cursor keys and joystick mixed, and the life at 10,000 run and checked.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: TAB y CAPS, la demostraci&oacute;n que juega la cabecera del cartucho, un r&eacute;cord que pasados los 9.999.990 se pisa con los puntos ya dados la vuelta, as&iacute; que los dos caen a cero, los cursores y el mando que se mezclan, y la vida de los 10.000 ejecutada y comprobada.')),
    dict(id="youkaiyashiki-fallos", clase="actualiza", clave="youkaiyashiki",
         fecha="2026-11-14T12:00:00+01:00",
         enlace="https://antxiko.github.io/YoukaiYashiki-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Youkai Yashiki: secrets and bugs',
                     es='Youkai Yashiki: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: the five keys, F1 and the demo that plays the BIOS, a high score that is overwritten with the wrapped score past 9,999,990 so both drop to zero, the cursor keys and joystick mixed, and the lives for points that the listing promised and the game does not give.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: las cinco teclas, F1 y la demostraci&oacute;n que juega la BIOS, un r&eacute;cord que pasados los 9.999.990 se pisa con los puntos ya dados la vuelta, as&iacute; que los dos caen a cero, los cursores y el mando que se mezclan, y las vidas por puntos que promet&iacute;a el listado y el juego no da.')),
    dict(id="sealofhades-fallos", clase="actualiza", clave="sealofhades",
         fecha="2026-11-14T11:00:00+01:00",
         enlace="https://antxiko.github.io/SealOfHades-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='The Seal of Hades: secrets and bugs',
                     es='The Seal of Hades: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: the hidden keys and the other cartridge, a high score that is overwritten with the wrapped score past 9,999,990 so both drop to zero, the cursor keys and joystick mixed, and the extra life at 30,000 run and checked.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: las teclas escondidas y el otro cartucho, un r&eacute;cord que pasados los 9.999.990 se pisa con los puntos ya dados la vuelta, as&iacute; que los dos caen a cero, los cursores y el mando que se mezclan, y la vida de m&aacute;s a los 30.000 ejecutada y comprobada.')),
    dict(id="stoneofwisdom-fallos", clase="actualiza", clave="stoneofwisdom",
         fecha="2026-11-14T10:00:00+01:00",
         enlace="https://antxiko.github.io/StoneOfWisdom-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='The Stone of Wisdom: secrets and bugs',
                     es='The Stone of Wisdom: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: the hidden keys and the passwords that are the titles, a high score that is overwritten with the wrapped score past 9,999,990 so both drop to zero, the cursor keys and joystick mixed, and a flag at 50,000 points that nobody reads.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: las teclas escondidas y las contrase&ntilde;as que son los t&iacute;tulos, un r&eacute;cord que pasados los 9.999.990 se pisa con los puntos ya dados la vuelta, as&iacute; que los dos caen a cero, los cursores y el mando que se mezclan, y una marca a los 50.000 puntos que nadie lee.')),
    dict(id="moai-fallos", clase="actualiza", clave="moai",
         fecha="2026-11-14T09:00:00+01:00",
         enlace="https://antxiko.github.io/MoaiNoHihou-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Moai no Hihou: secrets and bugs',
                     es='Moai no Hihou: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: the stage selector and the other hidden keys in one table, crushed enemies that score with bytes read from the middle of the code (up to 16,400 instead of 100-500, run with the game routine), a score with no cap, and the cursor keys and joystick added.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: el selector de fase y las otras teclas escondidas en una tabla, enemigos aplastados que punt&uacute;an con bytes le&iacute;dos en medio del c&oacute;digo (hasta 16.400 en vez de 100-500, ejecutado con la rutina del juego), unos puntos sin tope, y los cursores y el mando sumados.')),
    dict(id="koneko-fallos", clase="actualiza", clave="koneko",
         fecha="2026-11-13T23:00:00+01:00",
         enlace="https://antxiko.github.io/KonekoNoDaibouken-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Koneko no Daibouken: secrets and bugs',
                     es='Koneko no Daibouken: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: the stage lists go on past the goal house, with two screens that appear nowhere else (a log in the meadow on 2-2 and a waterfall on 3-3, built by running the ROM), a high score that drops to zero past 9,999,990, and the cursor keys and joystick mixed.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: las listas de las fases siguen detr&aacute;s de la casita de la meta, con dos pantallas que no salen en ning&uacute;n otro sitio (un tronco en el prado en la 2-2 y una cascada en la 3-3, montadas ejecutando la ROM), un r&eacute;cord que cae a cero pasados los 9.999.990, y los cursores y el mando que se mezclan.')),
    dict(id="igamangetsu-fallos", clase="actualiza", clave="igamangetsu",
         fecha="2026-11-13T22:00:00+01:00",
         enlace="https://antxiko.github.io/IgaNinpouchouMangetsujou-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Iga Ninpouchou Mangetsu-jou: secrets and bugs',
                     es='Iga Ninpouchou Mangetsu-jou: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: the six hidden tricks in one table, a high score that is overwritten with the wrapped score past 9,999,990 so both drop to zero, and the cursor keys and joystick mixed into another direction.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: los seis trucos escondidos en una tabla, un r&eacute;cord que pasados los 9.999.990 se pisa con los puntos ya dados la vuelta, as&iacute; que los dos caen a cero, y los cursores y el mando que se mezclan en otra direcci&oacute;n.')),
    dict(id="exoidezarea5-fallos", clase="actualiza", clave="exoidezarea5",
         fecha="2026-11-13T21:00:00+01:00",
         enlace="https://antxiko.github.io/ExoideZArea5-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Exoide-Z Area 5: secrets and bugs',
                     es='Exoide-Z Area 5: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: TAB and CAPS on the title, a high score that is overwritten with the wrapped score past 9,999,990 so both drop to zero, and the cursor keys and joystick mixed into another direction.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: TAB y CAPS en el t&iacute;tulo, un r&eacute;cord que pasados los 9.999.990 se pisa con los puntos ya dados la vuelta, as&iacute; que los dos caen a cero, y los cursores y el mando que se mezclan en otra direcci&oacute;n.')),
    dict(id="eaglefighter-fallos", clase="actualiza", clave="eaglefighter",
         fecha="2026-11-13T20:00:00+01:00",
         enlace="https://antxiko.github.io/EagleFighter-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Eagle Fighter: secrets and bugs',
                     es='Eagle Fighter: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: no hidden keys, the extra ten points per stage added in binary so the big plane is worth 0, 10 and 20 on stages 14 to 16, the cursor keys and joystick added together, and a score with no cap.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: ninguna tecla escondida, los diez puntos de m&aacute;s por fase sumados en binario, as&iacute; que el grande vale 0, 10 y 20 en las fases 14 a 16, los cursores y el mando sumados, y unos puntos sin tope.')),
    dict(id="shindobaddo-fallos", clase="actualiza", clave="shindobaddo",
         fecha="2026-11-13T19:00:00+01:00",
         enlace="https://antxiko.github.io/Shindobaddo-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Shindobaddo: secrets and bugs',
                     es='Shindobaddo: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: the keys at power-on, the controls, and a bug run with the game routine: past a million points, a new high score clears the top digit of both, and the score and the high score drop to 400.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: las teclas al encender, los mandos, y un fallo ejecutado con la rutina del juego: pasado el mill&oacute;n, el r&eacute;cord nuevo borra la cifra alta de los dos, y puntos y r&eacute;cord caen a 400.')),
    dict(id="exoidez-fallos", clase="actualiza", clave="exoidez",
         fecha="2026-11-13T18:00:00+01:00",
         enlace="https://antxiko.github.io/ExoideZ-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Exoide-Z: secrets and bugs',
                     es='Exoide-Z: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: keys 0-7 at power-on that make the ship crash-proof, the controller chosen by the title button, and a seven-digit score that the in-game scoreboard shows with six, so a million reads 000000.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: las teclas 0-7 al encender que hacen la nave invulnerable, el mando que elige el bot&oacute;n del t&iacute;tulo, y unos puntos de siete cifras que el marcador de la partida ense&ntilde;a con seis: un mill&oacute;n sale 000000.')),
    dict(id="iganinpouchou-fallos", clase="actualiza", clave="iganinpouchou",
         fecha="2026-11-13T17:00:00+01:00",
         enlace="https://antxiko.github.io/IgaNinpouchou-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Iga Ninpouchou: secrets and bugs',
                     es='Iga Ninpouchou: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: no hidden keys, the score cap that leaves 990,000, and the cursor keys and joystick that, used at once, send the ninja the other way (right and down go left).',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: ninguna tecla escondida, el tope de los puntos que deja 990.000, y los cursores y el mando que, a la vez, mandan al ninja al otro lado (derecha y abajo van a la izquierda).')),
    dict(id="iceworld-fallos", clase="actualiza", clave="iceworld",
         fecha="2026-11-13T16:00:00+01:00",
         enlace="https://antxiko.github.io/IceWorld-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Ice World: secrets and bugs',
                     es='Ice World: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: the ten passwords, F1 and F2 that no text mentions, stage 00 and an extra life after stage 9, the up-left diagonal that leaves the player standing still, the cursor keys and joystick added together, and a score with no cap that goes back to zero.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: las diez contrase&ntilde;as, F1 y F2 que ning&uacute;n texto cuenta, la fase 00 y una vida m&aacute;s tras la 9, la diagonal arriba-izquierda que deja quieto al protagonista, los cursores y el mando sumados, y unos puntos sin tope que vuelven a cero.')),
    dict(id="carfighter-fallos", clase="actualiza", clave="carfighter",
         fecha="2026-11-13T15:00:00+01:00",
         enlace="https://antxiko.github.io/CarFighter-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Car Fighter: secrets and bugs',
                     es='Car Fighter: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: no hidden keys, the cursor keys and the joystick that, used at once, send the car somewhere else (right and down turn left), and the score run and checked up to 999,999.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: ninguna tecla escondida, los cursores y el mando que, a la vez, mandan el coche a otro sitio (derecha y abajo giran a la izquierda), y los puntos ejecutados y comprobados hasta 999.999.')),
    dict(id="pachinkoufo-fallos", clase="actualiza", clave="pachinkoufo",
         fecha="2026-11-13T14:00:00+01:00",
         enlace="https://antxiko.github.io/PachinkoUFO-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Pachinko U.F.O.: secrets and bugs',
                     es='Pachinko U.F.O.: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: a ball that drops in after the last one saves the game (but only if it pays exactly 10), GAME OVER at 9,000 balls, a wait that is not reset after being saved, and the tile that was taken for the strength turns out to be the tray of balls.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: una bola que entra despu&eacute;s de la &uacute;ltima salva la partida (pero solo si paga 10 justas), el GAME OVER con 9.000 bolas, una espera que no vuelve a cero tras salvarse, y la casilla que se tom&oacute; por la fuerza resulta ser la bandeja de bolas.')),
    dict(id="excitingjockey-fallos", clase="actualiza", clave="excitingjockey",
         fecha="2026-11-13T13:00:00+01:00",
         enlace="https://antxiko.github.io/ExcitingJockey-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Exciting Jockey: secrets and bugs',
                     es='Exciting Jockey: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: no hidden keys, the payout that loses a carry so the money goes back to zero past 999,900, and the whip queue that repeats and loses lashes with more than eight, both run and measured.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: ninguna tecla escondida, el pago que pierde un acarreo y deja el dinero a cero pasados los 999.900, y la cola del l&aacute;tigo que repite y pierde latigazos con m&aacute;s de ocho, las dos cosas ejecutadas y medidas.')),
    dict(id="excitingbaseball-fallos", clase="actualiza", clave="excitingbaseball",
         fecha="2026-11-13T12:00:00+01:00",
         enlace="https://antxiko.github.io/ExcitingBaseball-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Exciting Baseball: secrets and bugs',
                     es='Exciting Baseball: secretos y fallos'),
         resumen=dict(
             en='A new page with the hunt through the code: every key the game reads and none hidden, the music bug that clears a vibrato in the BIOS instead of in the channel, and the scoreboard and the end of the game run and checked.',
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: todas las teclas que lee el juego y ninguna escondida, el fallo de la m&uacute;sica que borra un vibrato en la BIOS en vez de en el canal, y el marcador y el final de la partida ejecutados y comprobados.')),
    dict(id="skicommand-fallos", clase="actualiza", clave="skicommand",
         fecha="2026-11-13T11:00:00+01:00",
         enlace="https://antxiko.github.io/SkiCommand-disassembly/SECRETS-AND-BUGS.html",
         titulo=dict(en='Ski Command: secrets and bugs',
                     es='Ski Command: secretos y fallos'),
         resumen=dict(
             en="A new page with the hunt through the code: no hidden keys or unused screens, and a bug checked by running the game's own routine: past 999,900 points the score loses its first figure and shows 000000, while the high score stays at 999,900.",
             es='Una p&aacute;gina nueva con la caza por el c&oacute;digo: ni teclas escondidas ni pantallas sin usar, y un fallo comprobado ejecutando la propia rutina del juego: pasados los 999.900 puntos el marcador pierde la primera cifra y dice 000000, mientras el r&eacute;cord se queda en 999.900.')),
    dict(id="gameland-sprites", clase="actualiza", clave="gameland",
         fecha="2026-11-13T10:00:00+01:00",
         enlace="https://antxiko.github.io/GameLand-disassembly/THE-SPRITES.html",
         titulo=dict(en="Game Land: the program's own sprites, from the ROM",
                     es='Game Land: los sprites del propio programa, desde la ROM'),
         resumen=dict(
             en="A new page: Game Land lets you draw your own characters, so the only sprites in the ROM are the program's own, the cursors of its editors, a pattern and the clefs of the music editor, drawn here by running its own routine. Checked against openMSX: identical on 27,043 frames, 0 different.",
             es='Una p&aacute;gina nueva: Game Land deja dibujar los personajes, as&iacute; que los &uacute;nicos sprites de la ROM son los del propio programa, los cursores de sus editores, una trama y las claves del editor de m&uacute;sica, pintados aqu&iacute; ejecutando su propia rutina. Cotejado con openMSX: id&eacute;nticos en 27.043 cuadros, 0 distintos.')),
    dict(id="issunboushi-sprites", clase="actualiza", clave="issunboushi",
         fecha="2026-11-13T09:00:00+01:00",
         enlace="https://antxiko.github.io/IssunBoushi-disassembly/THE-SPRITES.html",
         titulo=dict(en='Issun-boushi no Donnamondai: the sprites, put together from the ROM',
                     es='Issun-boushi no Donnamondai: los sprites, montados desde la ROM'),
         resumen=dict(
             en="A new page: Issun-boushi to each side on land, with the copy of his drawings turned the other way that the game makes, and on the river in his rocking bowl, every enemy with its two sprites and the character of the end, all built from the cartridge's own tables and code. Checked against openMSX: Issun-boushi identical on 26,364 frames and the bowl on 15,967.",
             es='Una p&aacute;gina nueva: Issun-boushi a cada lado en tierra, con la copia de sus dibujos vuelta al otro lado que hace el juego, y en el r&iacute;o en su cuenco que se mece, cada enemigo con sus dos sprites y el personaje del final, todo montado desde las propias tablas y el c&oacute;digo del cartucho. Cotejado con openMSX: Issun-boushi id&eacute;ntico en 26.364 cuadros y el cuenco en 15.967.')),
    dict(id="youkaiyashiki-sprites", clase="actualiza", clave="youkaiyashiki",
         fecha="2026-11-13T08:00:00+01:00",
         enlace="https://antxiko.github.io/YoukaiYashiki-disassembly/THE-SPRITES.html",
         titulo=dict(en='Youkai Yashiki: the sprites, put together from the ROM',
                     es='Youkai Yashiki: los sprites, montados desde la ROM'),
         resumen=dict(
             en="A new page: the hero standing and walking in his two sprites, his weapon to each side, and the drawings and colours the code gives the ghosts, all built from the cartridge's own tables. Checked against openMSX: the hero identical on 26,999 frames and the weapon on 13,221, 0 different.",
             es='Una p&aacute;gina nueva: el protagonista de pie y andando en sus dos sprites, su arma hacia cada lado, y los dibujos y colores que el c&oacute;digo da a los fantasmas, todo montado desde las propias tablas del cartucho. Cotejado con openMSX: el protagonista id&eacute;ntico en 26.999 cuadros y el arma en 13.221, 0 distintos.')),
    dict(id="sealofhades-sprites", clase="actualiza", clave="sealofhades",
         fecha="2026-11-13T07:00:00+01:00",
         enlace="https://antxiko.github.io/SealOfHades-disassembly/THE-SPRITES.html",
         titulo=dict(en='The Seal of Hades: the sprites, put together from the ROM',
                     es='The Seal of Hades: los sprites, montados desde la ROM'),
         resumen=dict(
             en="A new page: the hero in his four sprites with the colours of each power, his shots, every kind of enemy with its two sprites and its drawings, and the big and small explosions, all built from the cartridge's own tables and code. Checked against openMSX: the hero identical on 41,128 frames and the enemies on 90,076.",
             es='Una p&aacute;gina nueva: el protagonista en sus cuatro sprites con los colores de cada poder, sus disparos, cada tipo de enemigo con sus dos sprites y sus dibujos, y las explosiones grande y chica, todo montado desde las propias tablas y el c&oacute;digo del cartucho. Cotejado con openMSX: el protagonista id&eacute;ntico en 41.128 cuadros y los enemigos en 90.076.')),
    dict(id="stoneofwisdom-sprites", clase="actualiza", clave="stoneofwisdom",
         fecha="2026-11-13T06:00:00+01:00",
         enlace="https://antxiko.github.io/StoneOfWisdom-disassembly/THE-SPRITES.html",
         titulo=dict(en='The Stone of Wisdom: the sprites, put together from the ROM',
                     es='The Stone of Wisdom: los sprites, montados desde la ROM'),
         resumen=dict(
             en="A new page: the hero to the four sides with his steps, his weapon in each direction, every kind of enemy, the stone, the sage in three sprites and the explosion, all built from the cartridge's own tables and code. Checked against openMSX: the enemies identical on 73,362 frames, the weapon on 5,818 and the hero on 29,434.",
             es='Una p&aacute;gina nueva: el protagonista hacia los cuatro lados con sus pasos, su arma en cada direcci&oacute;n, cada tipo de enemigo, la piedra, el sabio en tres sprites y la explosi&oacute;n, todo montado desde las propias tablas y el c&oacute;digo del cartucho. Cotejado con openMSX: los enemigos id&eacute;nticos en 73.362 cuadros, el arma en 5.818 y el protagonista en 29.434.')),
    dict(id="moai-sprites", clase="actualiza", clave="moai",
         fecha="2026-11-13T05:00:00+01:00",
         enlace="https://antxiko.github.io/MoaiNoHihou-disassembly/THE-SPRITES.html",
         titulo=dict(en='Moai no Hihou: the sprites, put together from the ROM',
                     es='Moai no Hihou: los sprites, montados desde la ROM'),
         resumen=dict(
             en="A new page: the hero standing, walking, jumping, punching, waiting and dying, each from its own table, and the ten kinds of things on the map with the drawings they change through, all built from the cartridge's own tables and code. Checked against openMSX: the things identical on 21,879 frames and the hero on 57,403.",
             es='Una p&aacute;gina nueva: el protagonista de pie, andando, saltando, golpeando, esperando y muriendo, cada cosa desde su propia tabla, y los diez tipos de cosas del mapa con los dibujos por los que cambian, todo montado desde las propias tablas y el c&oacute;digo del cartucho. Cotejado con openMSX: las cosas id&eacute;nticas en 21.879 cuadros y el protagonista en 57.403.')),
    dict(id="koneko-sprites", clase="actualiza", clave="koneko",
         fecha="2026-11-13T04:00:00+01:00",
         enlace="https://antxiko.github.io/KonekoNoDaibouken-disassembly/THE-SPRITES.html",
         titulo=dict(en='Koneko no Daibouken: the sprites, put together from the ROM',
                     es='Koneko no Daibouken: los sprites, montados desde la ROM'),
         resumen=dict(
             en="A new page: the kitten facing each way, hit, jumping, crouching and carrying something on its head, and every creature by its type, with the drawing table built for each scene, where the same number is a different creature, all from the cartridge's own tables and code. Checked against openMSX: the creatures identical on 150,573 frames and the kitten on 61,070.",
             es='Una p&aacute;gina nueva: el gatito mirando a cada lado, tocado, saltando, agachado y llevando algo en la cabeza, y cada bicho por su tipo, con la tabla de dibujos montada para cada escena, donde un mismo n&uacute;mero es un bicho distinto, todo desde las propias tablas y el c&oacute;digo del cartucho. Cotejado con openMSX: los bichos id&eacute;nticos en 150.573 cuadros y el gatito en 61.070.')),
    dict(id="igamangetsu-sprites", clase="actualiza", clave="igamangetsu",
         fecha="2026-11-13T03:00:00+01:00",
         enlace="https://antxiko.github.io/IgaNinpouchouMangetsujou-disassembly/THE-SPRITES.html",
         titulo=dict(en='Iga Ninpouchou: Mangetsu-jou: the sprites, put together from the ROM',
                     es='Iga Ninpouchou: Mangetsu-jou: los sprites, montados desde la ROM'),
         resumen=dict(
             en="A new page: the ninja facing each side, jumping, falling, crouching and hit, the enemy ninja of every type and stage, the stars, arrows and things that fall, and the five-sprite boss in the colours of each round, all built from the cartridge's own tables and code. Checked against openMSX: the ninja identical on 76,679 frames and the enemy ninja on 60,362.",
             es='Una p&aacute;gina nueva: el ninja mirando a cada lado, saltando, cayendo, agachado y tocado, los ninja enemigos de cada tipo y fase, las estrellas, flechas y cosas que caen, y el jefe de cinco sprites en los colores de cada vuelta, todo montado desde las propias tablas y el c&oacute;digo del cartucho. Cotejado con openMSX: el ninja id&eacute;ntico en 76.679 cuadros y los ninja enemigos en 60.362.')),
    dict(id="exoidezarea5-sprites", clase="actualiza", clave="exoidezarea5",
         fecha="2026-11-13T02:00:00+01:00",
         enlace="https://antxiko.github.io/ExoideZArea5-disassembly/THE-SPRITES.html",
         titulo=dict(en='Exoide-Z Area 5: the sprites, put together from the ROM',
                     es='Exoide-Z Area 5: los sprites, montados desde la ROM'),
         resumen=dict(
             en="A new page: the ship and its hit, every kind of enemy with the drawings it turns through and the colour that blinks, the big ship of the end, the bullets and the explosion, all built from the cartridge's own tables and code. Checked against openMSX: the ship identical on 55,725 frames and the enemies on 63,347.",
             es='Una p&aacute;gina nueva: la nave y cuando la tocan, cada tipo de enemigo con los dibujos por los que gira y el color que parpadea, la nave grande del final, las balas y la explosi&oacute;n, todo montado desde las propias tablas y el c&oacute;digo del cartucho. Cotejado con openMSX: la nave id&eacute;ntica en 55.725 cuadros y los enemigos en 63.347.')),
    dict(id="eaglefighter-sprites", clase="actualiza", clave="eaglefighter",
         fecha="2026-11-13T01:00:00+01:00",
         enlace="https://antxiko.github.io/EagleFighter-disassembly/THE-SPRITES.html",
         titulo=dict(en='Eagle Fighter: the sprites, put together from the ROM',
                     es='Eagle Fighter: los sprites, montados desde la ROM'),
         resumen=dict(
             en="A new page: the plane on the runway, in the air with the controller in its eight directions and crashed, the enemies of every type with their drawings to each side, the big one, the shots and the explosions, all built from the cartridge's own tables and code. Checked against openMSX: the enemies identical on 8,018 frames and the plane on 12,642.",
             es='Una p&aacute;gina nueva: el avi&oacute;n en la pista, en el aire con la palanca en sus ocho direcciones y estrellado, los enemigos de cada tipo con sus dibujos hacia cada lado, el grande, los tiros y las explosiones, todo montado desde las propias tablas y el c&oacute;digo del cartucho. Cotejado con openMSX: los enemigos id&eacute;nticos en 8.018 cuadros y el avi&oacute;n en 12.642.')),
    dict(id="shindobaddo-sprites", clase="actualiza", clave="shindobaddo",
         fecha="2026-11-13T00:00:00+01:00",
         enlace="https://antxiko.github.io/Shindobaddo-disassembly/THE-SPRITES.html",
         titulo=dict(en='Shindobaddo: the sprites, put together from the ROM',
                     es='Shindobaddo: los sprites, montados desde la ROM'),
         resumen=dict(
             en="A new page: Sindbad walking, striking with his scimitar, on the ladders, bouncing, falling and dead, the giant bird with its two wing drawings and the enemies, which are tiles, all drawn by running the game's own routines. Checked against openMSX: Sindbad identical on 17,021 frames and the enemies' tiles on 22,205, 0 different.",
             es='Una p&aacute;gina nueva: Simbad andando, golpeando con el alfanje, en las escaleras, rebotando, cayendo y muerto, el p&aacute;jaro gigante con sus dos dibujos de alas y los enemigos, que son casillas, todo pintado ejecutando las propias rutinas del juego. Cotejado con openMSX: Simbad id&eacute;ntico en 17.021 cuadros y las casillas de los enemigos en 22.205, 0 distintos.')),
    dict(id="exoidez-sprites", clase="actualiza", clave="exoidez",
         fecha="2026-11-12T23:00:00+01:00",
         enlace="https://antxiko.github.io/ExoideZ-disassembly/THE-SPRITES.html",
         titulo=dict(en='Exoide-Z: the sprites, put together from the ROM',
                     es='Exoide-Z: los sprites, montados desde la ROM'),
         resumen=dict(
             en='A new page: the ship and its shadow, the robot it turns into and its punches, the explosions, the five enemies in their four colours, the capsules and the big robot of each round, all built from the cartridge, whose own routines are run here to make the drawings with their mirror copies. Checked against openMSX: the enemies identical on 45,717 frames and the ship on 22,246, 0 different.',
             es='Una p&aacute;gina nueva: la nave y su sombra, el robot en que se convierte y sus pu&ntilde;etazos, las explosiones, los cinco enemigos en sus cuatro colores, las c&aacute;psulas y el robot grande de cada ronda, todo montado desde el cartucho, cuyas propias rutinas se ejecutan aqu&iacute; para hacer los dibujos con sus espejos. Cotejado con openMSX: los enemigos id&eacute;nticos en 45.717 cuadros y la nave en 22.246, 0 distintos.')),
    dict(id="iganinpouchou-sprites", clase="actualiza", clave="iganinpouchou",
         fecha="2026-11-12T22:00:00+01:00",
         enlace="https://antxiko.github.io/IgaNinpouchou-disassembly/THE-SPRITES.html",
         titulo=dict(en='Iga Ninpouchou: the sprites, put together from the ROM',
                     es='Iga Ninpouchou: los sprites, montados desde la ROM'),
         resumen=dict(
             en="A new page: the ninja walking, jumping, crouching and hit, almost invisible with the object, and his star; the ninja on the floors, who get two colours from a single sprite by showing body and details in turns; the arrow, the balls, the stars and what falls, all built from the cartridge's own tables and code. Checked against openMSX: the ninja identical on 19,464 frames, 0 different. And a fix: type 8 throws balls, not arrows; the arrow is type 1.",
             es='Una p&aacute;gina nueva: el ninja andando, saltando, agachado y tocado, casi invisible con el objeto, y su estrella; los ninja de los pisos, que sacan dos colores de un solo sprite ense&ntilde;ando cuerpo y detalles por turnos; la flecha, las bolas, las estrellas y lo que cae, todo montado desde las propias tablas y el c&oacute;digo del cartucho. Cotejado con openMSX: el ninja id&eacute;ntico en 19.464 cuadros, 0 distintos. Y una correcci&oacute;n: el tipo 8 tira bolas, no flechas; la flecha es el tipo 1.')),
    dict(id="iceworld-sprites", clase="actualiza", clave="iceworld",
         fecha="2026-11-12T21:00:00+01:00",
         enlace="https://antxiko.github.io/IceWorld-disassembly/THE-SPRITES.html",
         titulo=dict(en='Ice World: the sprites, put together from the ROM',
                     es='Ice World: los sprites, montados desde la ROM'),
         resumen=dict(
             en="A new page: the hero in his four directions with the hammer, hitting and losing, the thrown hammer and the points, and the two creatures, which are not sprites but pieces of tiles, walking, crushed and hatching, all built from the cartridge's own tables and code. Checked against openMSX: the hero identical on 48,058 frames and the creatures on 35,621, 0 different.",
             es='Una p&aacute;gina nueva: el protagonista en sus cuatro direcciones con el martillo, pegando y perdiendo, el martillo lanzado y los puntos, y los dos bichos, que no son sprites sino piezas de casillas, andando, aplastados y saliendo del huevo, todo montado desde las propias tablas y el c&oacute;digo del cartucho. Cotejado con openMSX: el protagonista id&eacute;ntico en 48.058 cuadros y los bichos en 35.621, 0 distintos.')),
    dict(id="carfighter-sprites", clase="actualiza", clave="carfighter",
         fecha="2026-11-12T20:00:00+01:00",
         enlace="https://antxiko.github.io/CarFighter-disassembly/THE-SPRITES.html",
         titulo=dict(en='Car Fighter: the sprites, put together from the ROM',
                     es='Car Fighter: los sprites, montados desde la ROM'),
         resumen=dict(
             en="A new page: the car in its four directions, the other cars and the truck, hit twice and blowing up, the bomb, the shot and the loose things, and the blast frame by frame, all built from the cartridge's own tables and code. Checked against openMSX: the drawing table identical on 49,805 frames, the cars on 41,057 and the trucks on 1,786.",
             es='Una p&aacute;gina nueva: el coche en sus cuatro direcciones, los otros coches y el cami&oacute;n, tocados y estallando, la bomba, el disparo y las cosas sueltas, y el estallido cuadro a cuadro, todo montado desde las propias tablas y el c&oacute;digo del cartucho. Cotejado con openMSX: la tabla de dibujos id&eacute;ntica en 49.805 cuadros, los coches en 41.057 y los camiones en 1.786.')),
    dict(id="pachinkoufo-sprites", clase="actualiza", clave="pachinkoufo",
         fecha="2026-11-12T19:00:00+01:00",
         enlace="https://antxiko.github.io/PachinkoUFO-disassembly/THE-SPRITES.html",
         titulo=dict(en='Pachinko U.F.O.: the sprites, put together from the ROM',
                     es='Pachinko U.F.O.: los sprites, montados desde la ROM'),
         resumen=dict(
             en="A new page: the launcher, the windmills, the ball and the U.F.O.s in their steps and colours, and the U.F.O.s frame by frame, all built from the cartridge's own tables. Checked against openMSX: the drawing table identical on 43,152 frames and the whole sprite table on 15,263.",
             es='Una p&aacute;gina nueva: el lanzador, los molinillos, la bola y los OVNIs en sus pasos y colores, y los OVNIs cuadro a cuadro, todo montado desde las propias tablas del cartucho. Cotejado con openMSX: la tabla de dibujos id&eacute;ntica en 43.152 cuadros y la tabla de sprites entera en 15.263.')),
    dict(id="excitingjockey-sprites", clase="actualiza", clave="excitingjockey",
         fecha="2026-11-12T18:00:00+01:00",
         enlace="https://antxiko.github.io/ExcitingJockey-disassembly/THE-SPRITES.html",
         titulo=dict(en='Exciting Jockey: the sprites, put together from the ROM',
                     es='Exciting Jockey: los sprites, montados desde la ROM'),
         resumen=dict(
             en="A new page: the horse's ten drawings in the four colours, its four animations (gallop, jump, fall and on the ground) at the pace the code walks them, and the jockey, all built from the cartridge's own tables. Checked against openMSX: the drawing table identical on 44,335 frames and the horses on 62,625.",
             es='Una p&aacute;gina nueva: los diez dibujos del caballo en los cuatro colores, sus cuatro animaciones (galope, salto, ca&iacute;da y en el suelo) al ritmo al que las recorre el c&oacute;digo, y el jinete, todo montado desde las propias tablas del cartucho. Cotejado con openMSX: la tabla de dibujos id&eacute;ntica en 44.335 cuadros y los caballos en 62.625.')),
    dict(id="excitingbaseball-sprites", clase="actualiza", clave="excitingbaseball",
         fecha="2026-11-12T17:00:00+01:00",
         enlace="https://antxiko.github.io/ExcitingBaseball-disassembly/THE-SPRITES.html",
         titulo=dict(en="Exciting Baseball: the sprites, put together from the ROM",
                     es="Exciting Baseball: los sprites, montados desde la ROM"),
         resumen=dict(
             en="A new page: every sprite drawing, with the left-hander's flipped on the fly, and the batter "
                "through his swing frame by frame, all built from the cartridge's own tables. Checked against "
                "openMSX: the drawing table identical on 11,922 frames and the batter on 5,989 with 0 different.",
             es="Una p&aacute;gina nueva: todos los dibujos de los sprites, con los del zurdo girados al vuelo, y el "
                "bateador en su swing cuadro a cuadro, todo montado desde las propias tablas del cartucho. "
                "Cotejado con openMSX: la tabla de dibujos id&eacute;ntica en 11.922 cuadros y el bateador en "
                "5.989, con 0 distintos.")),
    dict(id="skicommand-sprites", clase="actualiza", clave="skicommand",
         fecha="2026-11-12T16:00:00+01:00",
         enlace="https://antxiko.github.io/SkiCommand-disassembly/THE-SPRITES.html",
         titulo=dict(en="Ski Command: the sprites, put together from the ROM",
                     es="Ski Command: los sprites, montados desde la ROM"),
         resumen=dict(
             en="A new page: the skier's eleven drawings, the seven enemies in their four sizes and knocked down, "
                "the flying machine in its three colours and hit, and the course objects, all built from the "
                "cartridge's own tables; the jump and the crash frame by frame as the code does them. Checked "
                "against openMSX: the sprite drawing table identical on 17,989 frames, the skier and the machine "
                "with 0 different frames.",
             es="Una p&aacute;gina nueva: los once dibujos del esquiador, los siete enemigos en sus cuatro "
                "tama&ntilde;os y derribados, el aparato en sus tres colores y tocado, y los objetos de la pista, "
                "todo montado desde las propias tablas del cartucho; el salto y la ca&iacute;da cuadro a cuadro "
                "como los hace el c&oacute;digo. Cotejado con openMSX: la tabla de dibujos de los sprites "
                "id&eacute;ntica en 17.989 cuadros, el esquiador y el aparato con 0 cuadros distintos.")),
    dict(id="casio-cinco", clase="nuevo", clave="gameland",
         otras=["stoneofwisdom", "sealofhades", "youkaiyashiki", "issunboushi"],
         fecha="2026-11-12T12:00:00+01:00",
         titulo=dict(en="Five more Casio cartridges, Game Land among them",
                     es="Cinco cartuchos m&aacute;s de Casio, con Game Land"),
         resumen=dict(
             en="The Stone of Wisdom, The Seal of Hades, Youkai Yashiki, Issun-boushi no Donnamondai "
                "and Game Land, Casio's 1984 kit for making games without programming. Each one 100% "
                "explained, reassembled byte for byte and commented to 40% or more; the games played in "
                "GIF in openMSX and, in Game Land, a background drawn with its own LINE, BOX, CIRCLE and "
                "PAINT and two characters from its samples; the music from each cartridge's own sound "
                "engine, checked against openMSX.",
             es="The Stone of Wisdom, The Seal of Hades, Youkai Yashiki, Issun-boushi no Donnamondai y "
                "Game Land, el cartucho de Casio de 1984 para hacer juegos sin programar. Cada uno "
                "explicado al 100 %, reensamblado byte a byte y comentado al 40 % o m&aacute;s; las "
                "partidas, jugadas en GIF en openMSX y, en Game Land, un fondo dibujado con su propio LINE, "
                "BOX, CIRCLE y PAINT y dos personajes con sus muestras; las m&uacute;sicas, del propio motor "
                "de sonido de cada cartucho, cotejadas con openMSX.")),
    dict(id="casio-catorce", clase="nuevo", clave="skicommand",
         otras=["excitingbaseball", "excitingjockey", "pachinkoufo", "carfighter", "iceworld",
                "iganinpouchou", "exoidez", "shindobaddo", "eaglefighter", "exoidezarea5",
                "igamangetsu", "koneko", "moai"],
         fecha="2026-11-11T20:00:00+01:00",
         titulo=dict(en="Fourteen Casio cartridges, taken apart",
                     es="Catorce cartuchos de Casio, desmontados"),
         resumen=dict(
             en="Fourteen MSX cartridges by Casio, from 1984 to 1986: Ski Command, Exciting "
                "Baseball, Exciting Jockey, Pachinko U.F.O., Car Fighter, Ice World, Iga "
                "Ninpouchou, Exoide-Z, Shindobaddo Nanatsu no Bouken, Eagle Fighter, Exoide-Z "
                "Area 5, Iga Ninpouchou Mangetsu-jou no Tatakai, Koneko no Daibouken and Moai no "
                "Hihou. Each one 100% explained, reassembled byte for byte and commented to 40% "
                "or more; the titles from running the ROM, checked against openMSX; the games "
                "played in GIF in openMSX; the music from each cartridge's own sound engine, "
                "checked against openMSX frame by frame.",
             es="Catorce cartuchos de Casio para MSX, de 1984 a 1986: Ski Command, Exciting "
                "Baseball, Exciting Jockey, Pachinko U.F.O., Car Fighter, Ice World, Iga "
                "Ninpouchou, Exoide-Z, Shindobaddo Nanatsu no Bouken, Eagle Fighter, Exoide-Z "
                "Area 5, Iga Ninpouchou Mangetsu-jou no Tatakai, Koneko no Daibouken y Moai no "
                "Hihou. Cada uno explicado al 100 %, reensamblado byte a byte y comentado al 40 % "
                "o más; los títulos, de ejecutar la ROM, cotejados con openMSX; las partidas, "
                "jugadas en GIF en openMSX; las músicas, del propio motor de sonido de cada "
                "cartucho, cotejadas con openMSX cuadro a cuadro.")),
    dict(id="fred-ant-attack-msx", clase="nuevo", clave="fred-msx1",
         otras=("ant-attack-msx1",), fecha="2026-11-03T13:00:00+01:00",
         titulo=dict(en="Fred and Ant Attack come to the MSX",
                     es="Fred y Ant Attack llegan al MSX"),
         resumen=dict(
             en="Two Quicksilva Spectrum games converted into 64 KB MSX cartridges: "
                "native SCREEN 2 rendering, keyboard and PSG layers, disassemblies, "
                "reproducible IPS patches and no game image distributed. Araubi completed "
                "both games from beginning to end.",
             es="Dos juegos de Quicksilva para Spectrum convertidos en cartuchos de 64 KB "
                "para MSX: renderizado nativo en SCREEN 2, capas de teclado y PSG, "
                "desensamblados, parches IPS reproducibles y ninguna imagen del juego "
                "distribuida. Araubi complet&oacute; los dos juegos de principio a fin.")),
    dict(id="pooyan", clase="nuevo", clave="pooyan",
         fecha="2026-10-31T14:30:00+01:00",
         titulo=dict(en="Konami's Pooyan, taken apart",
                     es="Konami's Pooyan, desmontado"),
         resumen=dict(
             en="Konami's Pooyan, by Konami and Hudson Soft in 1985 on a Bee Card: its "
                "16 KB 100% explained and commented to 42.7%. The rounds where the wolves "
                "come down, the ones where they climb to the rock and the bonus round, the "
                "magenta wolf, the ladder, the stone and the boulder played in GIF; the "
                "logo and the two screens from the ROM, checked against openMSX; seven "
                "tunes from its own engine, identical to openMSX; a loop that never waits "
                "for the frame and a script that skips its first step, measured; and the "
                "code it shares with the other Konami cartridges in the series.",
             es="Konami's Pooyan, de Konami y Hudson Soft en 1985 en una Bee Card: sus "
                "16 KB explicados al 100 % y comentados al 42,7 %. Las rondas en que los "
                "lobos bajan, en las que suben a la roca y la de bonus, el lobo magenta, "
                "la escalera, la piedra y la roca jugados en GIF; el logotipo y las dos "
                "pantallas desde la ROM, cotejados con openMSX; siete músicas de su propio "
                "motor, idénticas a openMSX; un bucle que nunca espera al cuadro y un "
                "guion que se salta su primer paso, medidos; y el código que comparte con "
                "los demás Konami de la serie.")),
    dict(id="crazytrain", clase="nuevo", clave="crazytrain",
         fecha="2026-10-31T12:44:00+01:00",
         titulo=dict(en="Crazy Train, taken apart",
                     es="Crazy Train, desmontado"),
         resumen=dict(
             en="Crazy Train, made by Konami for Sony in 1983: its 8 KB 100% explained and "
                "commented to 42.2%. The pushes, the stations, the black trains, the "
                "crashes and the cleared stage played in GIF; the first eight boards from "
                "the ROM, checked dot by dot against openMSX; the tunes from its own "
                "engine; four measured bugs; and the code it shares with the other Konami "
                "cartridges in the series.",
             es="Crazy Train, de Konami para Sony en 1983: sus 8 KB explicados al 100 % y "
                "comentados al 42,2 %. Los empujones, las estaciones, los trenes negros, "
                "los choques y la fase superada jugados en GIF; los ocho primeros tableros "
                "desde la ROM, cotejados punto a punto con openMSX; las músicas de su "
                "propio motor; cuatro fallos medidos; y el código que comparte con los "
                "demás Konami de la serie.")),
    dict(id="sparkie-codigo-compartido", clase="actualiza", clave="sparkie",
         fecha="2026-10-31T11:48:35+01:00",
         enlace="https://antxiko.github.io/Sparkie-disassembly/UNDER-THE-HOOD.html",
         titulo=dict(en="Sparkie: the code it shares with the other Konami cartridges",
                     es="Sparkie: el código que comparte con los demás Konami"),
         resumen=dict(
             en="Sparkie compared instruction by instruction with the other 62 Konami "
                "cartridges in the series: none shares a single block with it.",
             es="Sparkie comparado instrucción por instrucción con los otros 62 cartuchos "
                "de Konami de la serie: ninguno comparte un solo bloque con él.")),
    dict(id="junofirst", clase="nuevo", clave="junofirst",
         fecha="2026-10-31T11:48:10+01:00",
         titulo=dict(en="Juno First, taken apart",
                     es="Juno First, desmontado"),
         resumen=dict(
             en="Juno First, made by Konami for Sony in 1983: its 8 KB 100% explained and "
                "commented to 41.8%. The waves, the capsule and its astronaut, the WARP, the "
                "special wave and the end of the wave played in GIF; the sprites, the ship "
                "and the wave picture from the cartridge, checked against openMSX; four tunes "
                "from its own engine, whole; and the code it shares with the other Konami "
                "cartridges in the series.",
             es="Juno First, de Konami para Sony en 1983: sus 8 KB explicados al 100 % y "
                "comentados al 41,8 %. Las oleadas, la cápsula y su astronauta, el WARP, la "
                "oleada especial y el final de la oleada jugados en GIF; los sprites, la nave "
                "y la figura de la oleada desde el cartucho, cotejados con openMSX; cuatro "
                "músicas de su propio motor, enteras; y el código que comparte con los demás "
                "Konami de la serie.")),
    dict(id="sparkie", clase="nuevo", clave="sparkie",
         fecha="2026-10-31T11:16:41+01:00",
         titulo=dict(en="Sparkie, taken apart",
                     es="Sparkie, desmontado"),
         resumen=dict(
             en="Sparkie, made by Konami for Sony in 1983: its 8 KB 100% explained and "
                "commented to 40.7%. The four mazes drawn from the ROM and checked against "
                "openMSX byte by byte; the bucket and its wave, the shots, the burning "
                "blocks, the bonus, TIME OVER and GAME OVER played in GIF; the characters, "
                "the texts and the two tunes from its own sound engine; and a score that "
                "breaks past one million points.",
             es="Sparkie, de Konami para Sony en 1983: sus 8 KB explicados al 100 % y "
                "comentados al 40,7 %. Los cuatro laberintos dibujados desde la ROM y "
                "cotejados con openMSX byte a byte; el cubo y su ola, los disparos, los "
                "bloques que arden, el premio, TIME OVER y GAME OVER jugados en GIF; los "
                "personajes, los textos y las dos músicas de su propio motor de sonido; y "
                "un marcador que se rompe al pasar del millón de puntos.")),
    dict(id="quarth", clase="nuevo", clave="quarth",
         fecha="2026-10-30T15:20:00+01:00",
         titulo=dict(en="Quarth, taken apart",
                     es="Quarth, desmontado"),
         resumen=dict(
             en="Konami's 1990 Quarth for MSX2, its 128 KB 100% explained and commented "
                "to 40.3%. The menu, the three modes, the ten stages, the pause and losing, "
                "the intro, the three demos and the ending, recorded in openMSX frame by "
                "frame and painted in GIF; 19 SCC tunes from its own engine (Metal Gear 2's) "
                "checked against openMSX; the texts and the credits, and a rules caption "
                "the game never shows.",
             es="El Quarth de Konami para MSX2 de 1990, sus 128 KB explicados al 100 % y "
                "comentados al 40,3 %. El menú, los tres modos, las diez fases, la pausa y "
                "perder, la presentación, las tres demostraciones y el final, grabados en "
                "openMSX cuadro a cuadro y pintados en GIF; 19 músicas del SCC de su propio "
                "motor (el de Metal Gear 2) cotejadas con openMSX; los textos y los "
                "créditos, y un rótulo de reglas que el juego no enseña nunca.")),
    dict(id="spacemanbow-demostraciones", clase="actualiza", clave="spacemanbow",
         fecha="2026-10-30T08:53:00+01:00",
         enlace="https://antxiko.github.io/SpaceManbow-disassembly/THE-SEQUENCES.html",
         titulo=dict(en="Space Manbow: the three demos, recorded in openMSX",
                     es="Space Manbow: las tres demostraciones, grabadas en openMSX"),
         resumen=dict(
             en="The three recorded demos, whole (stages 1, 2 and 4): since the running "
                "cartridge parts from the MSX at frame 68, they are recorded in openMSX, "
                "dumping the VRAM, the palette and the registers of every VDP frame, and "
                "painted with the same code as the other GIFs. Checked against openMSX "
                "screenshots, 0 different pixels; for that the drawing code had two fixes "
                "that also redo the other GIFs: register 18 moves the sprites too, and the "
                "line interrupts' registers arrive a few lines late.",
             es="Las tres demostraciones grabadas, enteras (fases 1, 2 y 4): como el "
                "cartucho ejecutado se separa del MSX en el cuadro 68, se graban en "
                "openMSX, volcando la VRAM, la paleta y los registros de cada cuadro del "
                "VDP, y se pintan con el mismo código que los demás GIF. Cotejadas con "
                "capturas de openMSX, 0 puntos distintos; para eso el dibujador tuvo dos "
                "arreglos que rehacen también los otros GIF: el registro 18 corre también "
                "los sprites, y los registros de las interrupciones de línea llegan unas "
                "líneas tarde.")),
    dict(id="spacemanbow-enemigos-sueltos", clase="actualiza", clave="spacemanbow",
         fecha="2026-10-29T23:47:00+01:00",
         enlace="https://antxiko.github.io/SpaceManbow-disassembly/THE-ENEMIES.html",
         titulo=dict(en="Space Manbow: each enemy on its own, the capsules and a font nobody loads",
                     es="Space Manbow: cada enemigo suelto, las cápsulas y una fuente que nadie carga"),
         resumen=dict(
             en="79 of the 82 enemy types cut out one by one, painted by the cartridge: "
                "each type removed from a copy of the game and what stops being seen. The "
                "seven capsule drawings, stage 6's boss fight whole (182 s), the code shared "
                "with the other Konami cartridges, a bug hunt (one harmless read of "
                "unwritten RAM in the whole game) and an unused font with a loader nothing "
                "calls. And the demo: with the Z80 counted in clock cycles it still parts "
                "at frame 68, so the pace is not the cause.",
             es="79 de los 82 tipos de enemigo recortados uno a uno, pintados por el "
                "cartucho: cada tipo quitado de una copia de la partida y lo que deja de "
                "verse. Los siete dibujos de las cápsulas, la pelea del jefe de la fase 6 "
                "entera (182 s), el código compartido con los otros Konami, una caza de "
                "fallos (una lectura de RAM sin escribir, inocua, en todo el juego) y una "
                "fuente sin usar con un cargador que nada llama. Y la demostración: con el "
                "Z80 contado por ciclos se sigue separando en el cuadro 68, así que el ritmo "
                "no es la causa.")),
    dict(id="spacemanbow-demostracion", clase="actualiza", clave="spacemanbow",
         fecha="2026-10-29T22:22:00+01:00",
         enlace="https://antxiko.github.io/SpaceManbow-disassembly/THE-SEQUENCES.html",
         titulo=dict(en="Space Manbow: where the demo parts from the MSX",
                     es="Space Manbow: dónde se separa la demostración del MSX"),
         resumen=dict(
             en="Why the recorded demo is not on the page, measured: the RAM at the "
                "start of every game frame in openMSX against the running cartridge. Up "
                "to frame 67 the game is the same and only what the interrupt moves "
                "differs; in frame 68 a shot hits on the MSX and misses here.",
             es="Por qué no está la demostración grabada, medido: la RAM al empezar "
                "cada cuadro de juego en openMSX contra el cartucho ejecutado. Hasta el "
                "cuadro 67 la partida es la misma y solo difiere lo que mueve la "
                "interrupción; en el 68 un disparo da en el MSX y aquí no.")),
    dict(id="spacemanbow", clase="nuevo", clave="spacemanbow",
         fecha="2026-10-29T20:06:00+01:00",
         titulo=dict(en="Space Manbow, taken apart",
                     es="Space Manbow, desmontado"),
         resumen=dict(
             en="Konami's 1989 Space Manbow for MSX2, its 256 KB 100% explained and "
                "commented to 40.9%. The nine stages drawn whole from the ROM with the "
                "cartridge's own map engine and checked tile by tile; the ship and every "
                "capsule, the enemies and the nine bosses, the intro and the ending in GIF "
                "played by the cartridge at the MSX's pace; the texts translated, 19 SCC "
                "tunes from its own engine checked against openMSX, and the debug keys and "
                "demo recorder left inside.",
             es="El Space Manbow de Konami para MSX2 de 1989, sus 256 KB explicados al "
                "100 % y comentados al 40,9 %. Las nueve fases dibujadas enteras desde la "
                "ROM con el motor del mapa del propio cartucho y cotejadas casilla a "
                "casilla; la nave y cada cápsula, los enemigos y los nueve jefes, la "
                "presentación y el final en GIF jugados por el cartucho al ritmo del MSX; "
                "los textos traducidos, 19 músicas del SCC de su propio motor cotejadas "
                "con openMSX, y las teclas de depuración y el grabador de demostraciones "
                "que se quedaron dentro.")),
    dict(id="metalgear2-metalgear", clase="actualiza", clave="metalgear2",
         fecha="2026-10-29T15:30:00+01:00",
         enlace="https://antxiko.github.io/MetalGear2-disassembly/UNDER-THE-HOOD.html",
         titulo=dict(en="Metal Gear 2: what it shares with Metal Gear",
                     es="Metal Gear 2: lo que comparte con Metal Gear"),
         resumen=dict(
             en="Both listings compared instruction by instruction: 1,484 bytes of code in runs of 16 "
                "bytes or more, 1.3 % of Metal Gear 2 (3.3 % of Metal Gear). What repeats is Konami's "
                "MSX2 library: the VDP, 1-3 bit characters turned into 4, the joystick, the Konami logo "
                "and the start-up. Sound, bank switching, texts and the guards' intelligence share "
                "nothing; the aiming is the same calculation, rewritten. 578 bytes of identical data.",
             es="Los dos listados comparados instrucción a instrucción: 1.484 bytes de código en tramos "
                "de 16 bytes o más, el 1,3 % de Metal Gear 2 (el 3,3 % de Metal Gear). Lo que se repite "
                "es la biblioteca de MSX2 de Konami: el VDP, los caracteres de 1 a 3 bits pasados a 4, "
                "el mando, el logotipo de Konami y el arranque. El sonido, los cambios de banco, los "
                "textos y la inteligencia de los guardias no comparten nada; la puntería es el mismo "
                "cálculo, reescrito. 578 bytes de datos iguales.")),
    dict(id="metalgear2-textos", clase="actualiza", clave="metalgear2",
         fecha="2026-10-29T08:21:00+01:00",
         titulo=dict(en="Metal Gear 2: all the texts translated, in story order",
                     es="Metal Gear 2: todos los textos traducidos, por la historia"),
         resumen=dict(
             en="The transceiver and the texts are now one page: the conversations, the 211 messages "
                "of the scenes (Natasha, the sewers, the bridge, Holly, BIG BOSS, the ending, the "
                "children) in story order, and the signs, every one next to its translation; the "
                "weapon and equipment descriptions too. Also: boss sprite sheets without one-colour "
                "flashes, enemy GIFs without a stray Snake, a screen for each part of the intro and "
                "the ending, and tunes 0x6B and 0x6E checked along every path a tune is asked for: "
                "nothing reaches them.",
             es="El transceptor y los textos son ya una sola página: las conversaciones, los 211 "
                "mensajes de las escenas (Natasha, las alcantarillas, el puente, Holly, BIG BOSS, el "
                "final, los niños) en el orden de la historia, y los letreros, cada uno al lado de su "
                "traducción; también las descripciones de las armas y el equipo. Además: hojas de los "
                "jefes sin los destellos de un color, GIF de enemigos sin un Snake fuera de sitio, una "
                "pantalla de cada parte de la presentación y del final, y las músicas 0x6B y 0x6E "
                "comprobadas por todos los caminos por los que se pide una música: nada llega a ellas.")),
    dict(id="metalgear2-cotejo", clase="actualiza", clave="metalgear2",
         fecha="2026-10-29T07:00:00+01:00",
         titulo=dict(en="Metal Gear 2: checked again, and fixed",
                     es="Metal Gear 2: cotejado otra vez, y arreglado"),
         resumen=dict(
             en="The enemies are now played in their whole room (the old boxes hid their movement "
                "and gave a sleeping soldier sprites by force), eleven different ones, each with "
                "its name. Snake's punch is trigger 2 and now shows. RUNNING MAN, Pettrovich and "
                "GREY FOX play their fights to the end, doing what each one waits for from the "
                "player, and every message can be read. The radar of the weapon screens is clean, "
                "and OVER is translated as it should be. NIGHT SIGHT and the start of several "
                "fights checked against openMSX.",
             es="Los enemigos salen ahora jugados en su sala entera (los recuadros de antes "
                "escondían su movimiento y a un soldado dormido le daban sprites a la fuerza), "
                "once distintos y cada uno con su nombre. El golpe de Snake es el disparo 2 y ya "
                "se ve. RUNNING MAN, Pettrovich y GREY FOX acaban su pelea, haciendo lo que cada "
                "uno espera del jugador, y todos los mensajes se leen. El radar de las pantallas "
                "de armas sale limpio y OVER se traduce como «cambio». NIGHT SIGHT y el principio "
                "de varias peleas, cotejados con openMSX.")),
    dict(id="metalgear2-bigboss", clase="actualiza", clave="metalgear2",
         fecha="2026-10-29T03:30:00+01:00",
         titulo=dict(en="Metal Gear 2: the BIG BOSS fight, and sprite sheets",
                     es="Metal Gear 2: la pelea con BIG BOSS y las hojas de sprites"),
         resumen=dict(
             en="The BIG BOSS fight now plays whole: the game starts it on the way back into "
                "zone 0x12 after GREY FOX, and the boss waits for Snake in room 6; checked "
                "against openMSX arriving the same way. Snake is drawn in every fight GIF, and "
                "next to the GIFs there are sprite sheets again, every drawing only once: Snake, "
                "the enemies and each boss.",
             es="La pelea con BIG BOSS sale ya entera: el juego la arranca al volver a la zona "
                "0x12 tras GREY FOX, y el jefe espera a Snake en la sala 6; cotejada con openMSX "
                "llegando por el mismo camino. Snake sale en todos los GIF de las peleas, y junto "
                "a los GIF vuelven las hojas de sprites, cada dibujo una sola vez: Snake, los "
                "enemigos y cada jefe.")),
    dict(id="metalgear2-gif", clave="metalgear2",
         clase="actualiza", fecha="2026-10-29T00:30:00+01:00",
         titulo=dict(en="Metal Gear 2: everything animated, played by the cartridge",
                     es="Metal Gear 2: todo lo animado, jugado por el cartucho"),
         resumen=dict(
             en="The eleven boss fights in order of appearance, 22 different enemies, Snake's "
                "moves and the radar, all as GIFs played by the cartridge at the MSX's own pace "
                "(one game frame every 5 of the VDP, measured in openMSX); the whole intro and "
                "ending in one GIF each; every weapon and item with its drawing; the transceiver "
                "conversations side by side with their translation; the two eggs, a boa and an "
                "owl. Fixed: broken boss sprites and a noisy radar, both faults of the emulator.",
             es="Las once peleas en orden de aparición, 22 enemigos distintos, lo que hace Snake "
                "y el radar, todo en GIF jugado por el cartucho al ritmo del MSX (un cuadro del "
                "juego cada 5 del VDP, medido en openMSX); la presentación y el final enteros en "
                "un GIF cada uno; cada arma y cada cosa con su dibujo; las conversaciones del "
                "transceptor junto a su traducción; los dos huevos, una boa y un búho. "
                "Arreglados los sprites rotos de los jefes y el ruido del radar, dos fallos "
                "del emulador.")),
    dict(id="metalgear2", clave="metalgear2",
         clase="nuevo", fecha="2026-10-28T19:00:00+01:00",
         titulo=dict(en="Metal Gear 2: Solid Snake, taken apart",
                     es="Metal Gear 2: Solid Snake, desmontado"),
         resumen=dict(
             en="Konami's 1990 Metal Gear 2: Solid Snake for MSX2, its 512 KB "
                "100% explained and commented to 45.9%. The 20 zones with their 274 "
                "rooms and 57 special rooms, Snake, the enemies, the eleven boss fights, "
                "the weapons, the equipment, the radar and the sequences painted by the "
                "cartridge itself and checked against openMSX; every transceiver "
                "conversation, the texts, 44 PSG and SCC tunes from its own engine and "
                "the debug monitor hidden in the last bank.",
             es="El Metal Gear 2: Solid Snake de Konami para MSX2 de 1990, sus 512 KB "
                "explicados al 100 % y comentados al 45,9 %. Las 20 zonas con sus 274 "
                "salas y 57 especiales, Snake, los enemigos, las once peleas, las armas, "
                "el equipo, el radar y las secuencias pintados por el propio cartucho y "
                "cotejados con openMSX; todas las conversaciones del transceptor, los "
                "textos, 44 músicas de PSG y SCC de su propio motor y el monitor de "
                "depuración escondido en el último banco.")),
    dict(id="codigo-compartido-konami", clave="serie-db",
         otras=["timepilot", "frogger", "supercobra", "athletic", "antarctic", "monkey",
                "billiards", "mahjong", "hyperolympic1", "hyperolympic2", "circus", "magicaltree",
                "comicbakery", "hyperrally", "skyjaguar", "golf", "mopiranger", "roadfighter",
                "pingpong", "soccer", "kingsvalley", "baseball", "knightmare", "penguinadventure",
                "vampirekiller", "goemon", "synthesizer", "nemesis2", "usas", "shalom",
                "metalgear", "galious", "kingkong2", "qbert", "hinotori", "twinbee",
                "boxing", "yiearkungfu2", "yiearkungfu", "tennis", "hypersports1", "hypersports2",
                "hypersports3", "gamemaster", "gamemaster2", "pennantrace", "pennantrace2", "kingsvalley2",
                "parodius", "nemesis3", "majutsushi", "contra", "salamander", "goonies",
                "cabbagepatch", "pippols", "nemesis", "f1spirit"],
         clase="actualiza", fecha="2026-10-25T19:00:00+01:00",
         enlace="https://antxiko.github.io/MSX-disassembly-database/THE-ROUTINES.html",
         titulo=dict(en="What Konami's cartridges share, routine by routine",
                     es="Lo que comparten los cartuchos de Konami, rutina a rutina"),
         resumen=dict(
             en="The 58 Konami disassemblies in the series compared with each other "
                "instruction by instruction, with the addresses set aside: 1,252 of the "
                "1,653 pairs share at least one block of code. The games' code pages now "
                "list the cartridges each one shares the most with, and the whole matrix is on "
                "The routines, in the series database. Nemesis 2 and Salamander lead with "
                "210 blocks; Pro Yakyuu and Pennant Race 2 share 119.",
             es="Los 58 desensamblados de Konami de la serie, comparados entre sí "
                "instrucción por instrucción y sin mirar las direcciones: 1.252 de las "
                "1.653 parejas comparten al menos un bloque de código. Las páginas del "
                "código de los juegos dicen ahora con qué cartuchos comparte más cada uno, y la "
                "matriz entera está en Las rutinas, en la base de datos de la serie. "
                "Nemesis 2 y Salamander van primero, con 210 bloques; el Pro Yakyuu y el "
                "Pennant Race 2 comparten 119.")),
    dict(id="pennantrace2", clave="pennantrace2",
         clase="nuevo", fecha="2026-10-25T09:30:00+02:00",
         titulo=dict(en="Gekitotsu Pennant Race 2, taken apart",
                     es="Gekitotsu Pennant Race 2, desmontado"),
         resumen=dict(
             en="Konami's 1989 Gekitotsu Pennant Race 2 for MSX2, 100% explained and "
                "commented to 40.4%. The screens, both stadiums whole, the pitching "
                "screen, the batter's swing, the play signs and the team sheet drawn "
                "from the ROM with the cartridge's own routines, the six teams with "
                "every player and how the ERA is worked out, the texts, the SELECT "
                "trick and 17 PSG and SCC tunes from its own engine; all checked "
                "against openMSX.",
             es="El Gekitotsu Pennant Race 2 de Konami para MSX2 de 1989, explicado al "
                "100 % y comentado al 40,4 %. Las pantallas, los dos estadios enteros, "
                "la pantalla del lanzamiento, el swing del bateador, los rótulos y la "
                "hoja dibujados desde la ROM con las rutinas del propio cartucho, los "
                "seis equipos con todos sus jugadores y cómo sale el 防御率, los textos, "
                "el truco de SELECT y 17 músicas de PSG y SCC de su propio motor; todo "
                "cotejado con openMSX.")),
    dict(id="majutsushi-ingles", clave="majutsushi-tutorial",
         clase="actualiza", fecha="2026-10-24T18:05:43+02:00",
         enlace="https://antxiko.github.io/Majutsushi-TutorialPatch/",
         titulo=dict(en="Hai no Majutsushi, in English",
                     es="Hai no Majutsushi, en inglés"),
         resumen=dict(
             en="The tutorial patch is now a full English translation: menus, rules, "
                "rivals, call menus, yaku and scores, the call-outs, the title logo "
                "(TILE MAGICIAN), the attract introduction with MAHJONG over the jigsaw, "
                "and digits and E S W N on the tiles in their four sizes. The tutorial "
                "is still on F1.",
             es="El parche del tutorial es ahora una traducción entera al inglés: "
                "menús, reglas, rivales, menús de llamada, yaku y puntos, los rótulos, "
                "el logotipo del título (TILE MAGICIAN), la presentación de la demo con "
                "MAHJONG sobre el puzle, y cifras y E S W N en las fichas en sus cuatro "
                "tallas. El tutorial sigue en F1.")),
    dict(id="majutsushi-tutorial-imagenes", clave="majutsushi-tutorial",
         clase="actualiza", fecha="2026-10-24T17:00:00+02:00",
         enlace="https://antxiko.github.io/Majutsushi-TutorialPatch/",
         titulo=dict(en="Hai no Majutsushi tutorial, now with the tiles",
                     es="El tutorial de Hai no Majutsushi, ahora con las fichas"),
         resumen=dict(
             en="Text alone did not teach anyone mahjong. The tutorial is now nine "
                "screens drawn with the game's own tiles, letters and kanji: the suits, "
                "winds and dragons, the goal, the sets, the calls, riichi and tsumo, and "
                "each menu entry beside its kanji.",
             es="Con texto solo no se aprende mahjong. El tutorial son ahora nueve "
                "pantallas dibujadas con las fichas, las letras y los kanji del propio "
                "juego: los palos, los vientos y dragones, el objetivo, las "
                "combinaciones, las llamadas, el riichi y el tsumo, y cada opción de los "
                "menús junto a sus kanji.")),
    dict(id="majutsushi-tutorial-gif", clave="majutsushi-tutorial",
         clase="actualiza", fecha="2026-10-24T13:30:00+02:00",
         enlace="https://antxiko.github.io/Majutsushi-TutorialPatch/",
         titulo=dict(en="Hai no Majutsushi tutorial patch: see it running",
                     es="Parche tutorial de Hai no Majutsushi: velo en marcha"),
         resumen=dict(
             en="The patch's page now opens with an animation of the tutorial, taken "
                "from the patched cartridge in openMSX: the menu, F1, the five pages "
                "and back to the menu.",
             es="La página del parche abre ahora con una animación del tutorial, sacada "
                "del cartucho parcheado en openMSX: el menú, F1, las cinco páginas y "
                "de vuelta al menú.")),
    dict(id="majutsushi-musica", clave="majutsushi",
         clase="actualiza", fecha="2026-10-24T12:05:00+02:00",
         enlace="https://antxiko.github.io/Majutsushi-disassembly/THE-MUSIC.html",
         titulo=dict(en="Hai no Majutsushi: the music, all 48 yaku measured, and what a game reads",
                     es="Hai no Majutsushi: la música, los 48 yaku medidos y lo que lee una partida"),
         resumen=dict(
             en="Fourteen PSG tunes and effects played by the cartridge's own engine (the "
                "title tune checked against openMSX frame by frame), with F1-F5 choosing "
                "the background music; every yaku code now seen coming out of the game; "
                "and fifteen minutes of play with a watchpoint on every ROM read.",
             es="Catorce músicas y efectos del PSG tocados por el motor del propio cartucho "
                "(la del título, cotejada con openMSX cuadro a cuadro), con F1-F5 eligiendo "
                "la música de fondo; cada código de yaku visto salir del juego; y quince "
                "minutos de partida vigilando cada lectura de la ROM.")),
    dict(id="majutsushi-tutorial", clave="majutsushi-tutorial",
         otras=["majutsushi"],
         clase="nuevo", fecha="2026-10-24T12:00:00+02:00",
         enlace="https://antxiko.github.io/Majutsushi-TutorialPatch/",
         titulo=dict(en="Hai no Majutsushi gets a tutorial in English",
                     es="Hai no Majutsushi estrena un tutorial en inglés"),
         resumen=dict(
             en="An IPS patch: F1 on the first menu opens five pages that explain "
                "how to play, the two menus, the calls, the rivals and the music "
                "keys. Everything else in the game is unchanged.",
             es="Un parche IPS: F1 en el primer menú abre cinco páginas que explican "
                "cómo se juega, los dos menús, las llamadas, los rivales y las teclas "
                "de la música. El resto del juego no cambia.")),
    dict(id="majutsushi", clave="majutsushi",
         clase="nuevo", fecha="2026-10-23T23:30:00+02:00",
         titulo=dict(en="Hai no Majutsushi - Mahjong 2, taken apart",
                     es="Hai no Majutsushi - Mahjong 2, desmontado"),
         resumen=dict(
             en="Konami's 1989 Japanese mahjong for MSX2, 100% explained and "
                "commented to 25.9%. The screens in order, the eight characters and "
                "the seven counters that give each its style (and drift with the hands "
                "you win), the ten rules, the yaku measured by running the game's own "
                "code, and the eight digital voices decoded from the ROM.",
             es="El mahjong japonés de Konami para MSX2 de 1989, explicado al 100 % y "
                "comentado al 25,9 %. Las pantallas en orden, los ocho personajes y "
                "los siete contadores que dan su estilo a cada uno (y que se "
                "desplazan con las manos que ganas), las diez reglas, los yaku "
                "medidos ejecutando el código del propio juego y las ocho voces "
                "digitales decodificadas de la ROM.")),
    dict(id="kingkong2-fallo", clave="kingkong2",
         clase="actualiza", fecha="2026-10-22T18:46:50+02:00",
         enlace="https://antxiko.github.io/KingKong2-disassembly/FINDINGS.html",
         titulo=dict(en="King Kong 2: ROCKMAN and STONEMAN never head for Mitchel at random",
                     es="King Kong 2: ROCKMAN y STONEMAN nunca van a por Mitchel al azar"),
         resumen=dict(
             en="A comparison that can never be met: the branch that aims at Mitchel is never taken from the random choice. Proved by the code itself.",
             es="Una comparación que no puede cumplirse: la rama que apunta a Mitchel nunca se toma desde la elección al azar. Prueba sacada del propio código.")),
    dict(id="knightmare-fallo", clave="knightmare",
         clase="actualiza", fecha="2026-10-22T18:46:45+02:00",
         enlace="https://antxiko.github.io/Knightmare-disassembly/FINDINGS.html",
         titulo=dict(en="Knightmare: frame 0x0B never gets the row adjustment",
                     es="Knightmare: el fotograma 0x0B nunca recibe el ajuste de fila"),
         resumen=dict(
             en="A mask that leaves 0, 4, 8 or 12 compared with 11: it can never be equal. Proved from the code; which frames appear in a game is not measured.",
             es="Una máscara que deja 0, 4, 8 o 12 se compara con 11: no puede ser igual. Prueba sacada del código; qué fotogramas salen en una partida no se ha medido.")),
    dict(id="hinotori-fallo", clave="hinotori",
         clase="actualiza", fecha="2026-10-22T18:46:40+02:00",
         enlace="https://antxiko.github.io/Hinotori-disassembly/FINDINGS.html",
         titulo=dict(en="Hinotori: a comparison for Gao that can never match",
                     es="Hinotori: una comparación de Gao que no puede cumplirse"),
         resumen=dict(
             en="It makes no difference to the game, because both paths lead to the same place; noted on the findings page.",
             es="No cambia nada en el juego, porque los dos caminos llevan al mismo sitio; queda anotada en la página de hallazgos.")),
    dict(id="gamemaster2-fallo", clave="gamemaster2",
         clase="actualiza", fecha="2026-10-22T18:46:35+02:00",
         enlace="https://antxiko.github.io/GameMaster2-disassembly/FINDINGS.html",
         titulo=dict(en="Game Master 2: the 24-bit subtraction lowers the wrong byte",
                     es="Game Master 2: la resta de 24 bits baja el byte que no es"),
         resumen=dict(
             en="The biorhythm's subtraction routine, on a borrow, lowers the fourth byte instead of the third. Measured by running the routine.",
             es="La rutina de resta del biorritmo, al pedir un préstamo, baja el cuarto byte en vez del tercero. Medido ejecutando la rutina.")),
    dict(id="nemesis3-fallos", clave="nemesis3",
         clase="actualiza", fecha="2026-10-22T18:46:30+02:00",
         enlace="https://antxiko.github.io/Nemesis3-disassembly/CURIOSITIES.html",
         titulo=dict(en="Nemesis 3: two comparisons that cannot be met",
                     es="Nemesis 3: dos comparaciones que no pueden cumplirse"),
         resumen=dict(
             en="Boss 4's limit ends up at 0xE8 instead of 0xF8, and one enemy never tells the lower half of the screen apart. Logical proofs from the code.",
             es="El tope del jefe 4 queda en 0xE8 y no en 0xF8, y un enemigo nunca distingue la mitad de abajo de la pantalla. Pruebas lógicas sacadas del código.")),
    dict(id="nemesis2-fallos", clave="nemesis2",
         clase="actualiza", fecha="2026-10-22T18:46:25+02:00",
         enlace="https://antxiko.github.io/Nemesis2-disassembly/FINDINGS.html",
         titulo=dict(en="Nemesis 2: two checks that cannot be met",
                     es="Nemesis 2: dos comprobaciones que no pueden cumplirse"),
         resumen=dict(
             en="Boss 2 goes down to 0x80 instead of 0x68, and the right-edge clipping never runs. Logical proofs from the code; the effect on screen is not measured.",
             es="El jefe 2 baja hasta 0x80 y no hasta 0x68, y el recorte del borde derecho nunca se ejecuta. Pruebas lógicas del código; el efecto en pantalla no se ha medido.")),
    dict(id="supercobra-fallo", clave="supercobra",
         clase="actualiza", fecha="2026-10-22T18:46:20+02:00",
         enlace="https://antxiko.github.io/SuperCobra-disassembly/FINDINGS.html",
         titulo=dict(en="Super Cobra: the terrain's shot ignores the row",
                     es="Super Cobra: el disparo del terreno ignora la fila"),
         resumen=dict(
             en="The carry of one comparison is lost before it is used, so every terrain shot in class 0 zones aims at the ship. Logical proof; effect in a game not measured.",
             es="El acarreo de una comparación se pierde antes de usarse, y todo disparo del terreno en las zonas de clase 0 apunta a la nave. Prueba lógica; el efecto en partida no se ha medido.")),
    dict(id="metalgear-fallos", clave="metalgear",
         clase="actualiza", fecha="2026-10-22T17:52:04+02:00",
         enlace="https://antxiko.github.io/MetalGear-disassembly/FINDINGS.html",
         titulo=dict(en="Metal Gear: two bugs in the game, measured",
                     es="Metal Gear: dos fallos del juego, medidos"),
         resumen=dict(
             en="Two bugs found by Manuel Pazos, now confirmed by running the "
                "cartridge's own routines: the weapon and equipment windows leave "
                "gaps when two slots in a row are empty, and only the slow guards "
                "ever drop a ration or ammo. Thanks to Néstor for bringing them in.",
             es="Dos fallos que encontró Manuel Pazos, comprobados ejecutando las "
                "rutinas del propio cartucho: las ventanas de armas y de equipo dejan "
                "huecos cuando hay dos seguidos, y solo los guardias lentos sueltan "
                "alguna vez una ración o munición. Gracias a Néstor por traerlos.")),
    dict(id="nemesis3", clave="nemesis3",
         clase="nuevo", fecha="2026-10-22T16:50:00+02:00",
         titulo=dict(en="Nemesis 3: The Eve of Destruction, taken apart",
                     es="Nemesis 3: The Eve of Destruction, desmontado"),
         resumen=dict(
             en="Konami's 1988 Nemesis 3 for MSX, 100% explained and commented to "
                "41.3%. The eleven stages with every route drawn from the ROM, the "
                "secret entrances and the three maps that open stages 10 and 11, the "
                "four ships with every weapon firing, the enemies, the bosses, the "
                "story and the ending animated, the pause passwords and 26 PSG and "
                "SCC tunes from its own engine; all checked against openMSX.",
             es="El Nemesis 3 de Konami para MSX de 1988, explicado al 100 % y "
                "comentado al 41,3 %. Las once fases con cada recorrido dibujado desde "
                "la ROM, las entradas secretas y los tres mapas que abren la 10 y la "
                "11, las cuatro naves con todas sus armas disparando, los enemigos, "
                "los jefes, la historia y el final animados, las claves de la pausa y "
                "26 músicas de PSG y SCC de su propio motor; todo cotejado con "
                "openMSX.")),
    dict(id="contra-enemigos-bases", clave="contra",
         clase="actualiza", fecha="2026-10-22T07:01:57+02:00",
         enlace="https://antxiko.github.io/Contra-disassembly/THE-ENEMIES.html",
         titulo=dict(en="Contra: the enemies of each stage, and the route through each base",
                     es="Contra: los enemigos de cada fase, y la ruta de cada base"),
         resumen=dict(
             en="The enemy sheet is now one row per stage, every figure with its "
                "stage's palette (none caught in the fade-in) and lined up in equal "
                "cells. And each 3D base now shows the route from the entrance to the "
                "core: the door to take in every room and where the other one leads.",
             es="La hoja de enemigos va ahora por fases, cada figura con la paleta de "
                "su fase (ninguna cogida en el fundido de entrada) y alineada en "
                "casillas iguales. Y cada base en 3D trae la ruta de la entrada al "
                "núcleo: la puerta que hay que tomar en cada sala y adónde lleva la "
                "otra.")),
    dict(id="contra", clave="contra",
         clase="nuevo", fecha="2026-10-21T22:39:45+02:00",
         titulo=dict(en="Contra: the MSX2 run and gun, taken apart",
                     es="Contra: el de MSX2, desmontado"),
         resumen=dict(
             en="Konami's 1989 Contra for MSX2, 100% explained and commented to "
                "40.9%. The nineteen stages with their whole maps and the one the "
                "game always skips, the four 3D bases with the map of their doors, "
                "the player with every weapon, the enemies, the bosses, the demos "
                "and the ending, the game saved on the Game Master 2 and 11 PSG and "
                "SCC tunes from its own engine; everything drawn by the cartridge "
                "itself and checked against openMSX.",
             es="El Contra de Konami para MSX2 de 1989, explicado al 100 % y "
                "comentado al 40,9 %. Las diecinueve fases con sus mapas enteros y la "
                "que el juego se salta siempre, las cuatro bases en 3D con el mapa de "
                "sus puertas, el jugador con todas sus armas, los enemigos, los jefes, "
                "las demostraciones y el final, la partida grabada en el Game Master 2 "
                "y 11 músicas de PSG y SCC de su propio motor; todo pintado por el "
                "propio cartucho y cotejado con openMSX.")),
    dict(id="dunkshot-rom-a", clave="dunkshot-msx2", clase="actualiza",
         fecha="2026-10-20T10:00:00+02:00",
         enlace="https://github.com/antxiko/DunkShot-MSX2-Patch",
         titulo=dict(en="Dunk Shot: the MSX2 patch now also fits the corrected ROM",
                     es="Dunk Shot: el parche MSX2 vale ya también para la ROM corregida"),
         resumen=dict(
             en="There is a second Dunk Shot ROM (GoodMSX [a]) that fixes bugs in the "
                "fouls and the scoring. It is the same program rebuilt, with almost "
                "everything at other addresses, so the old IPS cannot be used on it: it "
                "has its own, and the same tool builds both. On an NMS 8250 it goes from "
                "72.5 to 1.4 sprites not drawn per frame; on an MSX it plays as the "
                "original. Its commented disassembly and what differs between the two "
                "ROMs are in the Dunk Shot disassembly repository.",
             es="Hay una segunda ROM de Dunk Shot (GoodMSX [a]) que corrige fallos de "
                "las faltas y de la puntuación. Es el mismo programa reensamblado, con "
                "casi todo en otras direcciones, así que el IPS de siempre no sirve: "
                "tiene el suyo, y la misma herramienta genera los dos. En un NMS 8250 "
                "pasa de 72,5 a 1,4 sprites sin pintar por cuadro; en un MSX juega como "
                "el original. Su desensamblado comentado y lo que cambia entre las dos "
                "ROM están en el repositorio del desensamblado de Dunk Shot.")),
    dict(id="kingsvalley2-sprites", clave="kingsvalley2",
         clase="actualiza", fecha="2026-10-18T23:30:00+02:00",
         enlace="https://antxiko.github.io/KingsValley2-disassembly/VICK.html",
         titulo=dict(en="King's Valley II: the MSX2 sprites drawn as the V9938 draws them",
                     es="King's Valley II: los sprites de MSX2, pintados como los pinta el V9938"),
         resumen=dict(
             en="On the MSX2, Vick and the enemies are pairs of sprites whose colours are "
                "ORed together where they overlap; the second sprite was being left out "
                "wherever it did not overlap the first, so Vick's face came out black. Now "
                "Vick, the enemies, the demos and the sequences match openMSX. Also: the "
                "MSX objects sheet on a black background, and the SECRET COMMAND hints, "
                "F??T???L and ??Y?????, are FESTIVAL and TRYAGAIN: they only show with the "
                "Game Master 2 plugged in.",
             es="En MSX2, Vick y los enemigos son parejas de sprites cuyos colores se suman "
                "con OR donde se tapan; el segundo sprite se quedaba sin pintar donde no "
                "tapaba al primero, y la cara de Vick salía negra. Ahora Vick, los enemigos, "
                "las demostraciones y las secuencias casan con openMSX. Además: la hoja de "
                "objetos de MSX con fondo negro, y las pistas de SECRET COMMAND, F??T???L y "
                "??Y?????, son FESTIVAL y TRYAGAIN: solo salen con el Game Master 2 puesto.")),
    dict(id="kingsvalley2", clave="kingsvalley2",
         clase="nuevo", fecha="2026-10-18T22:00:00+02:00",
         titulo=dict(en="King's Valley II: the MSX and MSX2 cartridges, taken apart",
                     es="King's Valley II: los cartuchos de MSX y MSX2, desmontados"),
         resumen=dict(
             en="Konami's 1988 King's Valley II, The Seal of El Giza, on its two "
                "cartridges (RC-760 for MSX, RC-761 for MSX2) in a single listing: both "
                "100% explained and commented to 40%. The six pyramids with their 60 stages "
                "and 154 screens, Vick with each of his six tools, the four enemies with "
                "their names from the editor, the demos, the editor and where it saves, "
                "the passwords FESTIVAL and TRYAGAIN, the two hidden minigames and 16 PSG "
                "and SCC tunes from its own engine; everything drawn by running the "
                "cartridge and checked against openMSX.",
             es="El King's Valley II de Konami de 1988, El sello de El Giza, en sus dos "
                "cartuchos (RC-760 para MSX, RC-761 para MSX2) en un mismo listado: los "
                "dos explicados al 100 % y comentados al 40 %. Las seis pirámides con sus "
                "60 fases y 154 pantallas, Vick con cada una de sus seis herramientas, los "
                "cuatro enemigos con sus nombres del editor, las demostraciones, el editor "
                "y dónde graba, las contraseñas FESTIVAL y TRYAGAIN, los dos minijuegos "
                "escondidos y 16 músicas de PSG y SCC de su propio motor; todo pintado "
                "ejecutando el cartucho y cotejado con openMSX.")),
    dict(id="parodius", clave="parodius",
         clase="nuevo", fecha="2026-10-17T20:28:28+02:00",
         titulo=dict(en="Parodius: Tako saves the Earth, taken apart",
                     es="Parodius: Tako salva la Tierra, desmontado"),
         resumen=dict(
             en="Konami's 1988 Parodius for MSX, 100% explained and commented to "
                "40.1%. The six stages and the three secret ones with their whole "
                "maps, the five characters with every weapon firing, the six bosses, "
                "the explosions that shout in kana, the words you can type in the "
                "pause, the game saved on the Game Master 2, the intro and the "
                "ending translated, and 18 PSG and SCC tunes from its own engine; "
                "everything checked against openMSX.",
             es="El Parodius de Konami para MSX de 1988, explicado al 100 % y "
                "comentado al 40,1 %. Las seis fases y las tres secretas con sus "
                "mapas enteros, los cinco personajes con cada arma disparando, los "
                "seis jefes, las explosiones que gritan en kana, las palabras que se "
                "teclean en la pausa, la partida grabada en el Game Master 2, la "
                "presentación y el final traducidos, y 18 músicas de PSG y SCC de su "
                "propio motor; todo cotejado con openMSX.")),
    dict(id="salamander-enemigos", clave="salamander",
         clase="actualiza", fecha="2026-10-17T11:25:40+02:00",
         enlace="https://antxiko.github.io/Salamander-disassembly/THE-ENEMIES.html",
         titulo=dict(en="Salamander - Operation X: enemies named after metal bands",
                     es="Salamander - Operation X: enemigos con nombre de grupo de heavy"),
         resumen=dict(
             en="In the MSX version the enemies carry heavy metal band names: Celtic "
                "Frost, Nuclear Assault, M.O.D., Leper Messiah, Led Zep, Ozzy, Exodus... "
                "The enemies page now lists all 43, each with the series enemy it "
                "matches.",
             es="En la versión MSX los enemigos llevan nombres de grupos de heavy metal: "
                "Celtic Frost, Nuclear Assault, M.O.D., Leper Messiah, Led Zep, Ozzy, "
                "Exodus... La página de los enemigos trae ya los 43, cada uno con el "
                "enemigo de la serie al que corresponde.")),
    dict(id="salamander-jefes", clave="salamander",
         clase="actualiza", fecha="2026-10-17T11:22:06+02:00",
         enlace="https://antxiko.github.io/Salamander-disassembly/THE-BOSSES.html",
         titulo=dict(en="Salamander - Operation X: the bosses get their names",
                     es="Salamander - Operation X: los jefes, con su nombre"),
         resumen=dict(
             en="The cartridge does not name its bosses, but the MSX version has its "
                "own: Golem, Cruiser Tetran, Center Core, Dead End, Seducer, Enigma, "
                "Outer Limits and Metal Slave. Each one is matched to its boss by the "
                "stage, taken from the ROM's cards, and by its look.",
             es="El cartucho no nombra a sus jefes, pero la versión MSX tiene los suyos: "
                "Golem, Cruiser Tetran, Center Core, Dead End, Seducer, Enigma, Outer "
                "Limits y Metal Slave. Cada uno va con su jefe por la fase, sacada de los "
                "rótulos de la ROM, y por cómo es.")),
    dict(id="salamander-galerias", clave="salamander",
         clase="actualiza", fecha="2026-10-17T11:07:59+02:00",
         enlace="https://antxiko.github.io/Salamander-disassembly/THE-STAGES.html",
         titulo=dict(en="Salamander - Operation X: every route, enemy and boss on its page",
                     es="Salamander - Operation X: todos los recorridos, enemigos y jefes en su página"),
         resumen=dict(
             en="The stages page now shows the seven whole routes one after another, "
                "the enemies page the sheet of each stage, and the bosses page the "
                "eight bosses and the stage 7 core, each with its title.",
             es="La página de las fases enseña ya los siete recorridos enteros, uno "
                "detrás de otro; la de los enemigos, la hoja de cada fase, y la de los "
                "jefes, los ocho jefes y el núcleo de la fase 7, cada uno con su título.")),
    dict(id="salamander-paginas", clave="salamander",
         clase="actualiza", fecha="2026-10-17T10:57:04+02:00",
         titulo=dict(en="Salamander - Operation X: the web in three blocks",
                     es="Salamander - Operation X: la web en tres bloques"),
         resumen=dict(
             en="The pages are rearranged: first the game (the stages, the ship and "
                "its weapons, the enemies, the bosses, the sequences, the music and "
                "the texts), then the curiosities, and at the end what is under the "
                "hood. The home page keeps the numbers and the list of pages. The old "
                "addresses lead to the new pages.",
             es="Las páginas se reordenan: primero el juego (las fases, la nave y sus "
                "armas, los enemigos, los jefes, las secuencias, la música y los "
                "textos), después las curiosidades y al final lo de por dentro. La "
                "portada se queda con las cifras y la lista de páginas. Las "
                "direcciones de antes llevan a las páginas nuevas.")),
    dict(id="salamander-armas", clave="salamander",
         clase="actualiza", fecha="2026-10-17T10:38:38+02:00",
         enlace="https://antxiko.github.io/Salamander-disassembly/THE-SHIP.html",
         titulo=dict(en="Salamander - Operation X: the intro, the story and every weapon, animated",
                     es="Salamander - Operation X: la presentación, la historia y todas las armas, animadas"),
         resumen=dict(
             en="The intro, the whole story and the take-off as animations, every "
                "frame painted from openMSX's VRAM the way the TMS9918 paints it. "
                "The seven gauge boxes with the names of their weapons taken from "
                "the ROM, and the ship firing each one: NORMAL, TWIN, TRIPLE, the "
                "missiles, RIPPLE, ARMING, LASER, METEO, SCREW, the options, the "
                "F.FIELD and the bombs. Plus the capsules and the six items enemies "
                "drop. The bosses have no names in the cartridge, in English or "
                "Japanese. And the Konami screen gets its blue background back.",
             es="La presentación, la historia entera y el despegue animados, cada "
                "cuadro pintado desde la VRAM de openMSX como lo pinta el TMS9918. "
                "Las siete casillas del marcador con los nombres de sus armas sacados "
                "de la ROM, y la nave disparando cada una: NORMAL, TWIN, TRIPLE, los "
                "misiles, RIPPLE, ARMING, LASER, METEO, SCREW, las opciones, el "
                "F.FIELD y las bombas. Y las cápsulas y los seis objetos que sueltan "
                "los enemigos. Los jefes no tienen nombre en el cartucho, ni en inglés "
                "ni en japonés. Y la pantalla de Konami recupera su fondo azul.")),
    dict(id="salamander-juego", clave="salamander",
         clase="actualiza", fecha="2026-10-17T10:02:00+02:00",
         enlace="https://antxiko.github.io/Salamander-disassembly/THE-GAME.html",
         titulo=dict(en="Salamander - Operation X: the game page, tidied up",
                     es="Salamander - Operation X: la página del juego, ordenada"),
         resumen=dict(
             en="One picture per section with its caption, and the rest in tables "
                "of links: the seven routes, the enemies of each stage and the "
                "bosses. The intro and both endings are in now, screen by screen, "
                "each one identical pixel for pixel to openMSX's VRAM.",
             es="Una imagen por apartado con su pie, y el resto en tablas de "
                "enlaces: los siete recorridos, los enemigos de cada fase y los "
                "jefes. Y entran la presentación y los dos finales, pantalla a "
                "pantalla, cada una igual píxel a píxel a la VRAM de openMSX.")),
    dict(id="salamander", clave="salamander",
         clase="nuevo", fecha="2026-10-17T09:45:39+02:00",
         titulo=dict(en="Salamander - Operation X: Konami's MSX shooter, taken apart",
                     es="Salamander - Operation X: el matamarcianos de Konami para MSX, desmontado"),
         resumen=dict(
             en="Konami's 1987 Salamander for MSX, 100% explained and commented to "
                "44.6%. The seven stages with their whole routes (in three of them "
                "the screen turns through another map), the planet choice for "
                "stages 3 to 5, the eight bosses, both endings, and stage 7, "
                "OPERATION X, which only exists with Nemesis 2 in the other slot "
                "and takes its graphics from it. 20 PSG and SCC tunes from its "
                "own engine; everything checked against openMSX.",
             es="El Salamander de Konami para MSX de 1987, explicado al 100 % y "
                "comentado al 44,6 %. Las siete fases con su recorrido entero (en "
                "tres la pantalla se desvía por otro mapa), la elección de planeta "
                "para las fases 3 a 5, los ocho jefes, los dos finales y la fase 7, "
                "OPERATION X, que solo existe con Nemesis 2 en la otra ranura y "
                "saca de él sus gráficos. 20 músicas de PSG y SCC de su propio "
                "motor; todo cotejado con openMSX.")),
    dict(id="pennantrace-hoja", clave="pennantrace",
         clase="actualiza", fecha="2026-10-15T23:00:00+02:00",
         enlace="https://antxiko.github.io/PennantRace-disassembly/THE-SCREENS.html",
         titulo=dict(en="The Pro Yakyuu Gekitotsu Pennant Race: the finished-game sheet",
                     es="The Pro Yakyuu Gekitotsu Pennant Race: la hoja del partido acabado"),
         resumen=dict(
             en="The last screen: each team's at-bats, hits, home runs, strikeouts "
                "and walks, from a CPU against CPU game played to the end in "
                "openMSX at full speed, and checked at 0 bytes different. Its "
                "scrambled top band is explained too: the game clears the screen "
                "in four rectangles and leaves that band with whatever was there.",
             es="La última pantalla: los bateos, hits, home runs, ponches y bases "
                "por bolas de cada equipo, de un partido CPU contra CPU jugado hasta "
                "el final en openMSX a toda velocidad, y cotejada a 0 bytes distintos. "
                "Y explicado su trozo revuelto de arriba: el juego borra la pantalla en "
                "cuatro rectángulos y esa franja se queda con lo que había.")),
    dict(id="pennantrace-cambio", clave="pennantrace",
         clase="actualiza", fecha="2026-10-15T22:30:00+02:00",
         enlace="https://antxiko.github.io/PennantRace-disassembly/THE-SCREENS.html",
         titulo=dict(en="The Pro Yakyuu Gekitotsu Pennant Race: MEMBER CHANGE and the bases windows",
                     es="The Pro Yakyuu Gekitotsu Pennant Race: MEMBER CHANGE y las ventanitas de las bases"),
         resumen=dict(
             en="Two more screens drawn from the code and checked byte for byte "
                "against openMSX: the substitution screen, reached from the pause, "
                "and the two little windows with first and third base on the "
                "pitching screen.",
             es="Dos pantallas más dibujadas desde el código y cotejadas byte a byte "
                "con openMSX: el cambio de jugadores, al que se llega desde la "
                "pausa, y las dos ventanitas con la primera y la tercera base de la "
                "pantalla del lanzamiento.")),
    dict(id="pennantrace-cotejos", clave="pennantrace",
         clase="actualiza", fecha="2026-10-15T22:00:00+02:00",
         enlace="https://antxiko.github.io/PennantRace-disassembly/THE-SCREENS.html",
         titulo=dict(en="The Pro Yakyuu Gekitotsu Pennant Race: the whole field and every sign, checked",
                     es="The Pro Yakyuu Gekitotsu Pennant Race: todo el campo y todos los letreros, cotejados"),
         resumen=dict(
             en="The left and right field zones, which the demo never shows, are "
                "now checked against the openMSX VRAM from a WATCH game: 256 of 256 "
                "lines and 248 of 256, the other 8 being the OUT the game writes on "
                "top. The six pitching signs are checked too, LUCKY 7 by putting the "
                "seventh inning in RAM before the first pitch.",
             es="Las zonas izquierda y derecha del campo, que la demostración no "
                "enseña, ya están cotejadas con la VRAM de openMSX en un partido en "
                "WATCH: 256 de 256 líneas y 248 de 256, siendo las otras 8 el OUT que "
                "el juego escribe encima. Y los seis letreros del lanzamiento, LUCKY 7 "
                "poniendo la séptima entrada en la RAM antes del primer lanzamiento.")),
    dict(id="pennantrace-menus", clave="pennantrace",
         clase="actualiza", fecha="2026-10-15T21:30:00+02:00",
         enlace="https://antxiko.github.io/PennantRace-disassembly/THE-SCREENS.html",
         titulo=dict(en="The Pro Yakyuu Gekitotsu Pennant Race: the menus",
                     es="The Pro Yakyuu Gekitotsu Pennant Race: los menús"),
         resumen=dict(
             en="Seven more screens drawn from the code: choosing the teams, the "
                "starting pitchers, STARTING LINE-UP, TEAM EDIT, LEAGUE SELECTION, "
                "the PENNANT round and the results and standings, with its "
                "four-step long division for the percentage. Each one checked "
                "against the openMSX VRAM at 0 bytes different. Also: the pitching "
                "screen now matches in 818 of 864 blocks, after fixing how a VDP "
                "LINE is drawn.",
             es="Siete pantallas más dibujadas desde el código: la elección de "
                "equipos, los lanzadores iniciales, STARTING LINE-UP, TEAM EDIT, "
                "LEAGUE SELECTION, la jornada de PENNANT y los resultados y la "
                "clasificación, con su división larga para el porcentaje. Cada una "
                "cotejada con la VRAM de openMSX a 0 bytes distintos. Y la pantalla "
                "del lanzamiento coincide ahora en 818 de 864 bloques, tras "
                "corregir cómo se pinta un LINE del VDP.")),
    dict(id="pennantrace-jugadores", clave="pennantrace",
         clase="actualiza", fecha="2026-10-15T21:00:00+02:00",
         enlace="https://antxiko.github.io/PennantRace-disassembly/THE-SCREENS.html",
         titulo=dict(en="The Pro Yakyuu Gekitotsu Pennant Race: the players, animated",
                     es="The Pro Yakyuu Gekitotsu Pennant Race: los jugadores, animados"),
         resumen=dict(
             en="The batter's swing, the pitcher's four styles and the fielders "
                "and runners on the field, as GIFs built the way the game builds "
                "them: sprite attributes, colour indices and the patterns it "
                "copies piece by piece from the VRAM, with the timing of its code. "
                "Also the Konami logo, the animated intro, the mode menu and the "
                "pitching signs. Checked byte for byte against the openMSX VRAM.",
             es="El swing del bateador, los cuatro estilos del lanzador y los "
                "defensores y corredores en el campo, en GIF montados como los "
                "monta el juego: atributos de sprite, índices de color y los "
                "dibujos que copia a trozos dentro de la VRAM, con los tiempos de "
                "su código. Y el logo de Konami, la presentación animada, el menú "
                "y los letreros del lanzamiento. Cotejado byte a byte con la VRAM "
                "de openMSX.")),
    dict(id="pennantrace", clave="pennantrace",
         clase="nuevo", fecha="2026-10-15T20:30:00+02:00",
         titulo=dict(en="The Pro Yakyuu Gekitotsu Pennant Race: Konami's MSX2 baseball, taken apart",
                     es="The Pro Yakyuu Gekitotsu Pennant Race: el béisbol de Konami para MSX2, desmontado"),
         resumen=dict(
             en="Konami's 1988 MSX2 baseball, 100% explained and commented to "
                "43.7%. The six teams with their cards, the rules as the code has "
                "them (the ten-run rule, pitch speeds of 80 to 199 km/h, the TEAM "
                "EDIT caps), the PENNANT league and how it saves to disk or to the "
                "Game Master 2's SRAM. 26 PSG and SCC tunes from its own engine "
                "and 6 pictures drawn from the ROM, checked against openMSX.",
             es="El béisbol de Konami para MSX2 de 1988, explicado al 100 % y "
                "comentado al 43,7 %. Los seis equipos con sus fichas, las reglas "
                "como las tiene el código (las diez carreras, lanzamientos de 80 a "
                "199 km/h, los topes de TEAM EDIT), la liga PENNANT y cómo graba en "
                "disco o en la SRAM del Game Master 2. 26 músicas de PSG y SCC de "
                "su propio motor y 6 imágenes dibujadas desde la ROM, cotejadas con "
                "openMSX.")),
    dict(id="gamemaster2", clave="gamemaster2",
         clase="nuevo", fecha="2026-10-15T20:00:00+02:00",
         titulo=dict(en="Konami's Game Master 2: the cheat cartridge, its SRAM, Tennis and Hockey and a biorhythm, taken apart",
                     es="Konami's Game Master 2: el cartucho de trucos, su SRAM, Tennis and Hockey y un biorritmo, desmontado"),
         resumen=dict(
             en="Konami's 1987 cheat cartridge, 100% explained and commented to "
                "40.1%. How it gets into 30 games, MSX2 ones too, through H.TIMI; "
                "its 68 signatures; the SRAM file system; the two-player Tennis "
                "and Hockey with its rules and nine tunes; and the biorhythm. 24 "
                "screens drawn from the ROM on MSX and MSX2, checked against the "
                "running cartridge and openMSX.",
             es="El cartucho de trucos de Konami de 1987, explicado al 100 % y "
                "comentado al 40,1 %. Cómo se cuela en 30 juegos, también los de "
                "MSX2, por H.TIMI; sus 68 firmas; el sistema de ficheros de la "
                "SRAM; el Tennis and Hockey para dos con sus reglas y nueve "
                "músicas, y el biorritmo. 24 pantallas dibujadas desde la ROM en "
                "MSX y MSX2, cotejadas con el cartucho ejecutado y con openMSX.")),
    dict(id="gamemaster-cuentas-67", clave="gamemaster",
         clase="actualiza", fecha="2026-10-15T00:30:00+02:00",
         enlace="https://antxiko.github.io/GameMaster-disassembly/FINDINGS.html",
         titulo=dict(en="Konami's Game Master: the counts redone with 67 cartridges",
                     es="Konami's Game Master: las cuentas, rehechas con 67 cartuchos"),
         resumen=dict(
             en="The collection has grown since the Game Master was published, and "
                "two of its claims no longer held. The hook it looks for in the "
                "game's start-up is in 53 of the 60 Konami cartridges: the seven "
                "without it are the six MSX2 ones and the European version of the "
                "Game Master itself. The second header is in 16 games, not eight, "
                "and the rule by year still holds for all of them.",
             es="La colección ha crecido desde que se publicó el Game Master, y dos "
                "de sus afirmaciones ya no se sostenían. El gancho que busca en el "
                "arranque del juego lo llevan 53 de los 60 cartuchos de Konami: los "
                "siete que no son los seis de MSX2 y la versión europea del propio "
                "Game Master. La segunda cabecera la llevan 16 juegos, no ocho, y "
                "la regla del año se cumple en todos.")),
    dict(id="goemon-issue5-sala", clave="goemon",
         clase="actualiza", fecha="2026-10-14T23:00:00+02:00",
         enlace="https://antxiko.github.io/GanbareGoemon-disassembly/THE-GAME.html#the-lord-s-hall",
         titulo=dict(en="Ganbare Goemon: the province map and the lord's hall, animated",
                     es="Ganbare Goemon: el plano de la provincia y la sala del señor, animados"),
         resumen=dict(
             en="What theNestruo asked for in issue #5: the map shown before each "
                "area, with the province name in kanji, and the whole end-of-stage "
                "scene, with the retainers coming in, bowing and the lord speaking, "
                "one per stage, plus the angry lord. The scene is the cartridge's own "
                "code run frame by frame, drawn by ours, and both are checked against "
                "openMSX.",
             es="Lo que pedía theNestruo en el issue #5: el plano que sale antes de "
                "cada zona, con el nombre de la provincia en kanji, y la escena "
                "entera del final de cada fase, con los criados que entran, se "
                "inclinan y el señor que habla, una por fase, y también el señor "
                "enfadado. La escena es el código del propio cartucho ejecutado "
                "cuadro a cuadro y dibujado con el nuestro, y las dos están "
                "cotejadas con openMSX.")),
    dict(id="kingkong2-issue1-textos", clave="kingkong2",
         clase="actualiza", fecha="2026-10-14T22:00:00+02:00",
         enlace="https://antxiko.github.io/KingKong2-disassembly/THE-TEXTS.html",
         titulo=dict(en="King Kong 2: every text, with Imanok's translation, and a fix for its ending",
                     es="King Kong 2: todos los textos, con la traducción de Imanok, y un arreglo para su final"),
         resumen=dict(
             en="What theNestruo asked for in issue #1: a new page with all the "
                "Japanese in the ROM (the 56 conversations, the items, the ending "
                "and the labels), each with its address and what asks for it, next "
                "to the English and Spanish of the translation patches by Imanok, "
                "Manuel Pazos and Ramones. On the way we found that in both patches "
                "the text of ending 0 stops after its first line: one 0xFF where a "
                "0xFE should be. Seen in openMSX, and fixed with a one-byte IPS per "
                "language, on its own page.",
             es="Lo que pedía theNestruo en el issue #1: una página nueva con todo "
                "el japonés de la ROM (las 56 conversaciones, los objetos, el final "
                "y los rótulos), cada texto con su dirección y quién lo pide, al "
                "lado del inglés y el castellano de los parches de traducción de "
                "Imanok, Manuel Pazos y Ramones. De paso salió que en los dos "
                "parches el texto del final 0 se corta tras su primer renglón: un "
                "0xFF donde iba un 0xFE. Visto en openMSX, y arreglado con un IPS "
                "de un byte por idioma, en su propia página.")),
    dict(id="goemon-issue2-pasadizos", clave="goemon",
         clase="actualiza", fecha="2026-10-14T18:00:00+02:00",
         enlace="https://antxiko.github.io/GanbareGoemon-disassembly/THE-GAME.html#the-first-person-view",
         titulo=dict(en="Ganbare Goemon: the 42 secret passages, walked in first person",
                     es="Ganbare Goemon: los 42 pasadizos secretos, recorridos en primera persona"),
         resumen=dict(
             en="What theNestruo asked for in issue #2: the first-person view of "
                "the secret passages, drawn from the ROM. One GIF per passage, "
                "walked from the entrance, picking up everything inside and out "
                "through the exit, plus the 33 pieces the game builds the view "
                "from. Checked by running the cartridge's own routine on every "
                "cell and direction (16,696 views) and by walking passages in "
                "openMSX, identical to the pixel.",
             es="Lo que pedía theNestruo en el issue #2: la vista en primera "
                "persona de los pasadizos secretos, dibujada desde la ROM. Un GIF "
                "por pasadizo, recorrido desde la entrada cogiendo todo lo que "
                "hay y saliendo por la salida, y las 33 piezas con las que el "
                "juego monta la vista. Cotejado ejecutando la rutina del propio "
                "cartucho en todas las casillas y direcciones (16 696 vistas) y "
                "andando pasadizos en openMSX, iguales en cada punto.")),
    dict(id="goemon-issue3-finales", clave="goemon",
         clase="actualiza", fecha="2026-10-14T15:00:00+02:00",
         enlace="https://antxiko.github.io/GanbareGoemon-disassembly/THE-TEXTS.html",
         titulo=dict(en="Ganbare Goemon: the four endings, drawn from the ROM",
                     es="Ganbare Goemon: los cuatro finales, dibujados desde la ROM"),
         resumen=dict(
             en="What theNestruo asked for in issue #3: the screen of each of "
                "the four endings, which one you get depending on whether the "
                "neighbour cartridge is in the other slot and whether the seven "
                "stages were cleared one by one, plus the last screen, the same "
                "in all four: the kanji 終 (\"end\") made of 16 sprites. The text "
                "was checked by running the cartridge's own routine.",
             es="Lo que pedía theNestruo en el issue #3: la pantalla de cada uno "
                "de los cuatro finales, que sale uno u otro según haya un "
                "cartucho vecino en la otra ranura y se hayan pasado las siete "
                "fases una a una, y la última pantalla, igual en los cuatro: el "
                "kanji 終 («fin») hecho con 16 sprites. El texto se ha cotejado "
                "ejecutando la rutina del propio cartucho.")),
    dict(id="metalgear-textos-tablas", clave="metalgear",
         clase="actualiza", fecha="2026-10-14T13:00:00+02:00",
         enlace="https://antxiko.github.io/MetalGear-disassembly/THE-TEXTS.html",
         titulo=dict(en="Metal Gear: the texts page, now as real tables",
                     es="Metal Gear: la página de los textos, ahora en tablas de verdad"),
         resumen=dict(
             en="The texts page came out broken: the 159 texts and the weapon "
                "and item names showed only the table header, with every row "
                "below it as a loose paragraph full of bars. Now each one is a "
                "proper table, and so are the 23 labels. The texts themselves "
                "have not changed.",
             es="La página de los textos salió rota: de los 159 textos y de los "
                "nombres de armas y objetos solo se veía la cabecera de la "
                "tabla, y cada fila iba debajo como un párrafo suelto lleno de "
                "barras. Ahora cada una es una tabla, y también los 23 rótulos. "
                "Los textos no cambian.")),
    dict(id="goemon-issue1-textos", clave="goemon",
         clase="actualiza", fecha="2026-10-14T12:00:00+02:00",
         enlace="https://antxiko.github.io/GanbareGoemon-disassembly/THE-TEXTS.html",
         titulo=dict(en="Ganbare Goemon: every text in the cartridge, translated",
                     es="Ganbare Goemon: todos los textos del cartucho, traducidos"),
         resumen=dict(
             en="What theNestruo asked for in issue #1: a new page with all the "
                "Japanese in the ROM (the shopkeepers, the dice, the inn, the "
                "sayings and verse hints of the old man, what each lord says, "
                "the four endings and the secret words), each with its address, "
                "what asks for it in the code and a translation into English and "
                "Spanish. Measured: only two labels are never asked for, and "
                "one saying ends with 0xFF before its fourth line, which is "
                "still in the ROM with nothing pointing to it.",
             es="Lo que pedía theNestruo en el issue #1: una página nueva con "
                "todo el japonés de la ROM (los tenderos, los dados, la posada, "
                "las frases y los consejos en verso del viejo, lo que dice cada "
                "señor, los cuatro finales y las palabras secretas), cada texto "
                "con su dirección, quién lo pide en el código y una traducción "
                "al castellano y al inglés. Medido: solo hay dos rótulos que no "
                "pide nadie, y una frase acaba con un 0xFF antes de su cuarto "
                "renglón, que sigue en la ROM sin nadie que lo apunte.")),
    dict(id="metalgear-issue1-textos", clave="metalgear",
         clase="actualiza", fecha="2026-10-13T22:30:00+02:00",
         enlace="https://antxiko.github.io/MetalGear-disassembly/THE-TEXTS.html",
         titulo=dict(en="Metal Gear: every text in Japanese and English, side by side",
                     es="Metal Gear: todos los textos en japonés e inglés, uno al lado del otro"),
         resumen=dict(
             en="What theNestruo asked for in issue #1: a new page with the 159 "
                "texts taken from the English ROM and the Japanese one, plus a "
                "translation of the Japanese. The English version emptied 69 of "
                "them (every \"you got...\", Big Boss on each item, Steve's jokes "
                "about Diane) and, measured in the code, never asks for them. The "
                "page also shows the Japanese version's region lock, which the "
                "English one replaced with a lone ret.",
             es="Lo que pedía theNestruo en el issue #1: una página nueva con los "
                "159 textos sacados de la ROM inglesa y de la japonesa, más una "
                "traducción del japonés. La inglesa vació 69 (todos los «has "
                "conseguido...», Big Boss sobre cada objeto, las bromas de Steve "
                "sobre Diane) y, medido en el código, no los pide nunca. Además, "
                "el bloqueo de región de la japonesa, que la inglesa cambió por "
                "un ret suelto.")),
    dict(id="metalgear-issue2-objetos", clave="metalgear",
         clase="actualiza", fecha="2026-10-13T20:06:47+02:00",
         enlace="https://antxiko.github.io/MetalGear-disassembly/THE-GAME.html",
         titulo=dict(en="Metal Gear: the items and Snake talking on the transceiver",
                     es="Metal Gear: los objetos y Snake hablando por el transceptor"),
         resumen=dict(
             en="What theNestruo asked for in issue #2: the eight weapons and "
                "twenty-five items with their drawings and their names in the "
                "game's font, and the two alerts, \"!\" and \"!!\", which were "
                "cut in half. The transceiver has a single portrait, Snake's; "
                "now it talks, with the three mouth drawings the code picks "
                "letter by letter.",
             es="Lo que pedía theNestruo en el issue #2: las ocho armas y los "
                "veinticinco objetos con su dibujo y su nombre en la fuente del "
                "juego, y los dos avisos, «!» y «!!», que salían cortados por la "
                "mitad. El transceptor tiene un solo retrato, el de Snake; ahora "
                "habla, con los tres dibujos de la boca que el código elige "
                "letra a letra.")),
    dict(id="comicbakery-issue1-tienda", clave="comicbakery",
         clase="actualiza", fecha="2026-10-13T19:49:49+02:00",
         enlace="https://antxiko.github.io/ComicBakery-disassembly/THE-GAME.html",
         titulo=dict(en="Comic Bakery: the shop at the end of each day",
                     es="Comic Bakery: la tienda del final de cada jornada"),
         resumen=dict(
             en="As theNestruo asked in issue #1: the scene with the children "
                "at the BAKERY SHOP counter. The baker pushes in the cart, each "
                "child gets a loaf, a bonus of 600 per loaf is paid and the "
                "balloon on the roof says HEY, NICE or FINE depending on the "
                "loaves. With fewer than four, it says how many are missing and "
                "a life is lost. Taken by running the cartridge, frame by "
                "frame, with ten loaves and with three.",
             es="Como pedía theNestruo en el issue #1: la escena de los niños "
                "en el mostrador de la BAKERY SHOP. El panadero mete el carro, "
                "cada niño recibe un pan, se cobran 600 por pan y el globo del "
                "tejado dice HEY, NICE o FINE según los panes. Con menos de "
                "cuatro, dice cuántos faltan y se pierde una vida. Sacada "
                "ejecutando el cartucho, cuadro a cuadro, con diez panes y con "
                "tres.")),
    dict(id="goemon-issue4-sprites-or", clave="goemon",
         clase="actualiza", fecha="2026-10-13T19:11:03+02:00",
         enlace="https://antxiko.github.io/GanbareGoemon-disassembly/THE-GAME.html",
         titulo=dict(en="Ganbare Goemon: the enemies get their third colour",
                     es="Ganbare Goemon: los enemigos recuperan su tercer color"),
         resumen=dict(
             en="theNestruo saw it in issue #4: on the web the enemies had two "
                "colours and in the game three or more. The sprite drawing "
                "dropped the CC bit (0x40) of the colour; the game uses it so "
                "that a sprite joins the one before it and their colours mix "
                "with OR where they overlap. Drawn now as the V9938 does it: "
                "the rat is brown, the scroll carrier white and black, the "
                "bandit red and black.",
             es="theNestruo lo vio en el issue #4: en la web los enemigos "
                "tenían dos colores y en el juego tres o más. El dibujo de los "
                "sprites tiraba el bit CC (0x40) del color; el juego lo usa para "
                "que un sprite se junte con el de antes y sus colores se sumen "
                "con OR donde se tocan. Pintados ahora como lo hace el V9938: "
                "la rata es marrón, el del rollo blanco y negro, el bandido "
                "rojo y negro.")),
    dict(id="shalom", clave="shalom",
         clase="nuevo", fecha="2026-10-13T18:40:04+02:00",
         titulo=dict(en="Shalom: Knightmare III: a world of 512 rooms, nine bosses and the story, taken apart",
                     es="Shalom: Knightmare III: un mundo de 512 salas, nueve jefes y la historia, desmontado"),
         resumen=dict(
             en="Konami's 1987 MSX adventure, 100% explained and commented to "
                "42.7%. The world and its dungeons, the 268 visible characters with "
                "their names, the nine action scenes with their bosses, the story "
                "in eight panels and the opening scene drawn from the ROM; the 902 "
                "Japanese texts and 42 tunes taken from the cartridge. Read in the "
                "code: a cloak that stops half the hits and a password that holds "
                "the whole game.",
             es="La aventura MSX de Konami de 1987, explicada al 100 % y comentada "
                "al 42,7 %. El mundo y sus mazmorras, los 268 personajes que se ven "
                "con su nombre, las nueve escenas de acción con sus jefes, la "
                "historia en ocho viñetas y la escena inicial dibujados desde la ROM; "
                "los 902 textos en japonés y 42 músicas sacados del cartucho. Leído "
                "en el código: una capa que para la mitad de los golpes y una "
                "contraseña que guarda la partida entera."),
    ),
    dict(id="circus-musica", clave="circus",
         clase="actualiza", fecha="2026-10-13T11:00:10+02:00",
         enlace="https://antxiko.github.io/CircusCharlie-disassembly/THE-MUSIC.html",
         titulo=dict(en="Circus Charlie: the music, taken from its engine and checked against openMSX",
                     es="Circus Charlie: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="4 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked; the tunes had stalled on a value the game passes in a spare register. ",
             es="4 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados; se habían atascado en un valor que el juego pasa en un registro auxiliar. "),
    ),
    dict(id="twinbee-musica", clave="twinbee",
         clase="actualiza", fecha="2026-10-13T11:00:10+02:00",
         enlace="https://antxiko.github.io/TwinBee-disassembly/THE-MUSIC.html",
         titulo=dict(en="TwinBee: the music, taken from its engine and checked against openMSX",
                     es="TwinBee: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="33 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="33 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="nemesis2-musica", clave="nemesis2",
         clase="actualiza", fecha="2026-10-13T02:32:24+02:00",
         enlace="https://antxiko.github.io/Nemesis2-disassembly/THE-MUSIC.html",
         titulo=dict(en="Nemesis 2: the music, taken from its engine and checked against openMSX",
                     es="Nemesis 2: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="22 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. It has the SCC chip too: its five wavetable channels are mixed with the PSG and checked against openMSX.",
             es="22 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. Lleva además el chip SCC: sus cinco canales de onda se mezclan con el PSG y se han cotejado con openMSX."),
    ),
    dict(id="metalgear-musica", clave="metalgear",
         clase="actualiza", fecha="2026-10-13T02:32:24+02:00",
         enlace="https://antxiko.github.io/MetalGear-disassembly/THE-MUSIC.html",
         titulo=dict(en="Metal Gear: the music, taken from its engine and checked against openMSX",
                     es="Metal Gear: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="28 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="28 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="goemon-musica", clave="goemon",
         clase="actualiza", fecha="2026-10-13T02:32:24+02:00",
         enlace="https://antxiko.github.io/GanbareGoemon-disassembly/THE-MUSIC.html",
         titulo=dict(en="Ganbare Goemon: the music, taken from its engine and checked against openMSX",
                     es="Ganbare Goemon: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="16 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="16 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="galious-musica", clave="galious",
         clase="actualiza", fecha="2026-10-13T02:32:24+02:00",
         enlace="https://antxiko.github.io/MazeOfGalious-disassembly/THE-MUSIC.html",
         titulo=dict(en="The Maze of Galious: the music, taken from its engine and checked against openMSX",
                     es="The Maze of Galious: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="16 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="16 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="hinotori-musica", clave="hinotori",
         clase="actualiza", fecha="2026-10-13T02:32:24+02:00",
         enlace="https://antxiko.github.io/Hinotori-disassembly/THE-MUSIC.html",
         titulo=dict(en="Hinotori: the music, taken from its engine and checked against openMSX",
                     es="Hinotori: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="40 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="40 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="kingkong2-musica", clave="kingkong2",
         clase="actualiza", fecha="2026-10-13T02:32:24+02:00",
         enlace="https://antxiko.github.io/KingKong2-disassembly/THE-MUSIC.html",
         titulo=dict(en="King Kong 2: the music, taken from its engine and checked against openMSX",
                     es="King Kong 2: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="22 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="22 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="vampirekiller-musica", clave="vampirekiller",
         clase="actualiza", fecha="2026-10-13T02:32:24+02:00",
         enlace="https://antxiko.github.io/VampireKiller-disassembly/THE-MUSIC.html",
         titulo=dict(en="Vampire Killer: the music, taken from its engine and checked against openMSX",
                     es="Vampire Killer: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="24 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="24 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="penguinadventure-musica", clave="penguinadventure",
         clase="actualiza", fecha="2026-10-13T02:32:24+02:00",
         enlace="https://antxiko.github.io/PenguinAdventure-disassembly/THE-MUSIC.html",
         titulo=dict(en="Penguin Adventure: the music, taken from its engine and checked against openMSX",
                     es="Penguin Adventure: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="29 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="29 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="nemesis-musica", clave="nemesis",
         clase="actualiza", fecha="2026-10-13T02:32:24+02:00",
         enlace="https://antxiko.github.io/Nemesis-disassembly/THE-MUSIC.html",
         titulo=dict(en="Nemesis: the music, taken from its engine and checked against openMSX",
                     es="Nemesis: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="14 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="14 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="qbert-musica", clave="qbert",
         clase="actualiza", fecha="2026-10-13T02:32:24+02:00",
         enlace="https://antxiko.github.io/Qbert-disassembly/THE-MUSIC.html",
         titulo=dict(en="Q*bert: the music, taken from its engine and checked against openMSX",
                     es="Q*bert: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="30 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="30 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="knightmare-musica", clave="knightmare",
         clase="actualiza", fecha="2026-10-13T02:32:24+02:00",
         enlace="https://antxiko.github.io/Knightmare-disassembly/THE-MUSIC.html",
         titulo=dict(en="Knightmare: the music, taken from its engine and checked against openMSX",
                     es="Knightmare: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="21 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="21 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="yiearkungfu2-musica", clave="yiearkungfu2",
         clase="actualiza", fecha="2026-10-13T02:32:24+02:00",
         enlace="https://antxiko.github.io/YieArKungFu2-disassembly/THE-MUSIC.html",
         titulo=dict(en="Yie Ar Kung-Fu II: the music, taken from its engine and checked against openMSX",
                     es="Yie Ar Kung-Fu II: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="12 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="12 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="boxing-musica", clave="boxing",
         clase="actualiza", fecha="2026-10-13T02:32:24+02:00",
         enlace="https://antxiko.github.io/Boxing-disassembly/THE-MUSIC.html",
         titulo=dict(en="Boxing: the music, taken from its engine and checked against openMSX",
                     es="Boxing: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="13 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="13 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="goonies-musica", clave="goonies",
         clase="actualiza", fecha="2026-10-13T01:02:26+02:00",
         enlace="https://antxiko.github.io/Goonies-disassembly/THE-MUSIC.html",
         titulo=dict(en="The Goonies: the music, taken from its engine and checked against openMSX",
                     es="The Goonies: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="17 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="17 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="hypersports3-musica", clave="hypersports3",
         clase="actualiza", fecha="2026-10-13T01:02:25+02:00",
         enlace="https://antxiko.github.io/HyperSports3-disassembly/THE-MUSIC.html",
         titulo=dict(en="Hyper Sports 3: the music, taken from its engine and checked against openMSX",
                     es="Hyper Sports 3: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="17 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="17 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="soccer-musica", clave="soccer",
         clase="actualiza", fecha="2026-10-13T01:02:25+02:00",
         enlace="https://antxiko.github.io/KonamisSoccer-disassembly/THE-MUSIC.html",
         titulo=dict(en="Konami's Soccer: the music, taken from its engine and checked against openMSX",
                     es="Konami's Soccer: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="7 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="7 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="pingpong-musica", clave="pingpong",
         clase="actualiza", fecha="2026-10-13T01:02:25+02:00",
         enlace="https://antxiko.github.io/KonamisPingPong-disassembly/THE-MUSIC.html",
         titulo=dict(en="Konami's Ping Pong: the music, taken from its engine and checked against openMSX",
                     es="Konami's Ping Pong: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="10 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="10 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="roadfighter-musica", clave="roadfighter",
         clase="actualiza", fecha="2026-10-13T01:02:25+02:00",
         enlace="https://antxiko.github.io/RoadFighter-disassembly/THE-MUSIC.html",
         titulo=dict(en="Road Fighter: the music, taken from its engine and checked against openMSX",
                     es="Road Fighter: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="11 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="11 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="mopiranger-musica", clave="mopiranger",
         clase="actualiza", fecha="2026-10-13T01:02:25+02:00",
         enlace="https://antxiko.github.io/MopiRanger-disassembly/THE-MUSIC.html",
         titulo=dict(en="Mopi Ranger: the music, taken from its engine and checked against openMSX",
                     es="Mopi Ranger: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="11 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="11 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="kingsvalley-musica", clave="kingsvalley",
         clase="actualiza", fecha="2026-10-13T01:02:25+02:00",
         enlace="https://antxiko.github.io/KingsValley-disassembly/THE-MUSIC.html",
         titulo=dict(en="King's Valley: the music, taken from its engine and checked against openMSX",
                     es="King's Valley: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="15 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="15 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="yiearkungfu-musica", clave="yiearkungfu",
         clase="actualiza", fecha="2026-10-13T01:02:25+02:00",
         enlace="https://antxiko.github.io/YieArKungFu-disassembly/THE-MUSIC.html",
         titulo=dict(en="Yie Ar Kung-Fu: the music, taken from its engine and checked against openMSX",
                     es="Yie Ar Kung-Fu: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="9 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="9 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="pippols-musica", clave="pippols",
         clase="actualiza", fecha="2026-10-13T01:02:25+02:00",
         enlace="https://antxiko.github.io/Pippols-disassembly/THE-MUSIC.html",
         titulo=dict(en="Pippols: the music, taken from its engine and checked against openMSX",
                     es="Pippols: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="16 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="16 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="baseball-musica", clave="baseball",
         clase="actualiza", fecha="2026-10-13T00:36:55+02:00",
         enlace="https://antxiko.github.io/KonamisBaseball-disassembly/THE-MUSIC.html",
         titulo=dict(en="Konami's Baseball: the music, taken from its engine and checked against openMSX",
                     es="Konami's Baseball: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="11 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="11 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="golf-musica", clave="golf",
         clase="actualiza", fecha="2026-10-13T00:36:55+02:00",
         enlace="https://antxiko.github.io/KonamisGolf-disassembly/THE-MUSIC.html",
         titulo=dict(en="Konami's Golf: the music, taken from its engine and checked against openMSX",
                     es="Konami's Golf: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="7 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="7 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="skyjaguar-musica", clave="skyjaguar",
         clase="actualiza", fecha="2026-10-13T00:36:55+02:00",
         enlace="https://antxiko.github.io/SkyJaguar-disassembly/THE-MUSIC.html",
         titulo=dict(en="Sky Jaguar: the music, taken from its engine and checked against openMSX",
                     es="Sky Jaguar: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="10 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="10 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="tennis-musica", clave="tennis",
         clase="actualiza", fecha="2026-10-13T00:36:55+02:00",
         enlace="https://antxiko.github.io/KonamisTennis-disassembly/THE-MUSIC.html",
         titulo=dict(en="Konami's Tennis: the music, taken from its engine and checked against openMSX",
                     es="Konami's Tennis: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="9 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="9 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="hyperrally-musica", clave="hyperrally",
         clase="actualiza", fecha="2026-10-13T00:36:55+02:00",
         enlace="https://antxiko.github.io/HyperRally-disassembly/THE-MUSIC.html",
         titulo=dict(en="Hyper Rally: the music, taken from its engine and checked against openMSX",
                     es="Hyper Rally: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="13 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="13 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="hypersports2-musica", clave="hypersports2",
         clase="actualiza", fecha="2026-10-13T00:36:55+02:00",
         enlace="https://antxiko.github.io/HyperSports2-disassembly/THE-MUSIC.html",
         titulo=dict(en="Hyper Sports 2: the music, taken from its engine and checked against openMSX",
                     es="Hyper Sports 2: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="21 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="21 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="cabbagepatch-musica", clave="cabbagepatch",
         clase="actualiza", fecha="2026-10-13T00:36:55+02:00",
         enlace="https://antxiko.github.io/CabbagePatchKids-disassembly/THE-MUSIC.html",
         titulo=dict(en="Cabbage Patch Kids: the music, taken from its engine and checked against openMSX",
                     es="Cabbage Patch Kids: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="15 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="15 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="hypersports1-musica", clave="hypersports1",
         clase="actualiza", fecha="2026-10-13T00:36:54+02:00",
         enlace="https://antxiko.github.io/HyperSports1-disassembly/THE-MUSIC.html",
         titulo=dict(en="Hyper Sports 1: the music, taken from its engine and checked against openMSX",
                     es="Hyper Sports 1: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="10 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="10 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="comicbakery-musica", clave="comicbakery",
         clase="actualiza", fecha="2026-10-13T00:08:58+02:00",
         enlace="https://antxiko.github.io/ComicBakery-disassembly/THE-MUSIC.html",
         titulo=dict(en="Comic Bakery: the music, taken from its engine and checked against openMSX",
                     es="Comic Bakery: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="16 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="16 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="magicaltree-musica", clave="magicaltree",
         clase="actualiza", fecha="2026-10-13T00:08:57+02:00",
         enlace="https://antxiko.github.io/MagicalTree-disassembly/THE-MUSIC.html",
         titulo=dict(en="Magical Tree: the music, taken from its engine and checked against openMSX",
                     es="Magical Tree: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="11 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="11 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="hyperolympic2-musica", clave="hyperolympic2",
         clase="actualiza", fecha="2026-10-13T00:08:57+02:00",
         enlace="https://antxiko.github.io/HyperOlympic2-disassembly/THE-MUSIC.html",
         titulo=dict(en="Hyper Olympic 2: the music, taken from its engine and checked against openMSX",
                     es="Hyper Olympic 2: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="6 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="6 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="hyperolympic1-musica", clave="hyperolympic1",
         clase="actualiza", fecha="2026-10-13T00:08:57+02:00",
         enlace="https://antxiko.github.io/HyperOlympic1-disassembly/THE-MUSIC.html",
         titulo=dict(en="Hyper Olympic 1: the music, taken from its engine and checked against openMSX",
                     es="Hyper Olympic 1: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="10 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="10 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="mahjong-musica", clave="mahjong",
         clase="actualiza", fecha="2026-10-13T00:08:57+02:00",
         enlace="https://antxiko.github.io/KonamisMahjongDojo-disassembly/THE-MUSIC.html",
         titulo=dict(en="Konami's Mahjong Dojo: the music, taken from its engine and checked against openMSX",
                     es="Konami's Mahjong Dojo: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="5 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="5 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="billiards-musica", clave="billiards",
         clase="actualiza", fecha="2026-10-13T00:08:57+02:00",
         enlace="https://antxiko.github.io/KonamisBilliards-disassembly/THE-MUSIC.html",
         titulo=dict(en="Konami's Billiards: the music, taken from its engine and checked against openMSX",
                     es="Konami's Billiards: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="5 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="5 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="supercobra-musica", clave="supercobra",
         clase="actualiza", fecha="2026-10-12T23:40:05+02:00",
         enlace="https://antxiko.github.io/SuperCobra-disassembly/THE-MUSIC.html",
         titulo=dict(en="Super Cobra: the music, taken from its engine and checked against openMSX",
                     es="Super Cobra: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="4 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="4 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="frogger-musica", clave="frogger",
         clase="actualiza", fecha="2026-10-12T23:40:05+02:00",
         enlace="https://antxiko.github.io/Frogger-disassembly/THE-MUSIC.html",
         titulo=dict(en="Frogger: the music, taken from its engine and checked against openMSX",
                     es="Frogger: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="3 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="3 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="timepilot-musica", clave="timepilot",
         clase="actualiza", fecha="2026-10-12T23:40:05+02:00",
         enlace="https://antxiko.github.io/TimePilot-disassembly/THE-MUSIC.html",
         titulo=dict(en="Time Pilot: the music, taken from its engine and checked against openMSX",
                     es="Time Pilot: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="2 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="2 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="monkey-musica", clave="monkey",
         clase="actualiza", fecha="2026-10-12T23:40:05+02:00",
         enlace="https://antxiko.github.io/MonkeyAcademy-disassembly/THE-MUSIC.html",
         titulo=dict(en="Monkey Academy: the music, taken from its engine and checked against openMSX",
                     es="Monkey Academy: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="9 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="9 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="antarctic-musica", clave="antarctic",
         clase="actualiza", fecha="2026-10-12T23:17:40+02:00",
         enlace="https://antxiko.github.io/AntarcticAdventure-disassembly/THE-MUSIC.html",
         titulo=dict(en="Antarctic Adventure: the music, taken from its engine and checked against openMSX",
                     es="Antarctic Adventure: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="4 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="4 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="athletic-musica", clave="athletic",
         clase="actualiza", fecha="2026-10-12T23:09:05+02:00",
         enlace="https://antxiko.github.io/AthleticLand-disassembly/THE-MUSIC.html",
         titulo=dict(en="Athletic Land: the music, taken from its engine and checked against openMSX",
                     es="Athletic Land: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="6 tunes of the cartridge, made by running its own sound engine "
                "frame by frame; the PSG writes match openMSX in every frame "
                "checked. ",
             es="6 músicas del cartucho, sacadas ejecutando su propio motor de "
                "sonido cuadro a cuadro; lo que escribe en el PSG casa con "
                "openMSX en todos los cuadros cotejados. "),
    ),
    dict(id="usas-musica", clave="usas",
         clase="actualiza", fecha="2026-10-12T21:05:15+02:00",
         enlace="https://antxiko.github.io/TreasureOfUsas-disassembly/THE-MUSIC.html",
         titulo=dict(en="The Treasure of Usas: the music, taken from its engine and checked against openMSX",
                     es="The Treasure of Usas: la música, sacada del motor y cotejada con openMSX"),
         resumen=dict(
             en="Every tune in the cartridge, made by running its own bank 13 sound "
                "engine frame by frame; the PSG writes match openMSX in every frame "
                "checked. And a finding: each ruin's tune changes with the mood of "
                "whoever goes in, up to two semitones higher or lower and with "
                "another instrument. 32 pieces to listen to.",
             es="Todas las músicas del cartucho, sacadas ejecutando su propio motor "
                "de sonido del banco 13 cuadro a cuadro; lo que escribe en el PSG "
                "casa con openMSX en todos los cuadros cotejados. Y un hallazgo: la "
                "música de cada ruina cambia con el ánimo del que entra, hasta dos "
                "semitonos más alta o más baja y con otro instrumento. 32 piezas "
                "para escuchar."),
    ),
    dict(id="usas", clave="usas",
         clase="nuevo", fecha="2026-10-12T19:20:26+02:00",
         titulo=dict(en="The Treasure of Usas: five ruins and four moods, taken apart",
                     es="The Treasure of Usas: cinco ruinas y cuatro estados de ánimo, desmontado"),
         resumen=dict(
             en="Konami's 1987 MSX2 cartridge, 100% explained and commented to "
                "40.1%. The 20 stages with their enemies, traps and items, the "
                "antechambers, the outside map, the bosses, Wit and Cles with their "
                "faces drawn from the ROM. What each mood changes, read in the code: "
                "a double jump, walking on thin air, the shot and the blow. And what "
                "four other Konami cartridges give in the other slot.",
             es="El cartucho MSX2 de Konami de 1987, explicado al 100 % y comentado "
                "al 40,1 %. Las 20 fases con sus enemigos, trampas y objetos, las "
                "antesalas, el mapa de fuera, los jefes, Wit y Cles con sus caras "
                "dibujados desde la ROM. Lo que cambia cada estado de ánimo, leído "
                "en el código: el doble salto, andar sobre el vacío, el disparo y el "
                "golpe. Y lo que dan cuatro cartuchos de Konami en el otro slot."),
    ),
    dict(id="nemesis2", clave="nemesis2",
         clase="nuevo", fecha="2026-10-11T00:45:06+02:00",
         titulo=dict(en="Nemesis 2: twelve stages, five bosses and the cartridge next door, taken apart",
                     es="Nemesis 2: doce fases, cinco jefes y el cartucho de al lado, desmontado"),
         resumen=dict(
             en="Konami's 1987 MSX cartridge with SCC, 100% explained and commented "
                "to 43.4%. The twelve stages, the five bosses, the 65 enemy types, "
                "the ship and the seven captured weapons drawn from the ROM. And "
                "what the cartridge in the other slot changes: three words in the "
                "pause with Q*bert, the equipment kept with The Maze of Galious, a "
                "penguin ship with Penguin Adventure; three secret stages and the "
                "way back.",
             es="El cartucho MSX con SCC de Konami de 1987, explicado al 100 % y "
                "comentado al 43,4 %. Las doce fases, los cinco jefes, los 65 tipos "
                "de enemigo, la nave y las siete armas que se capturan dibujados "
                "desde la ROM. Y lo que cambia el cartucho del otro slot: tres "
                "palabras en la pausa con Q*bert, el equipo guardado con The Maze "
                "of Galious, la nave pingüino con Penguin Adventure; tres fases "
                "secretas y la vuelta."),
    ),
    dict(id="metalgear", clave="metalgear",
         clase="nuevo", fecha="2026-10-09T15:24:32+02:00",
         titulo=dict(en="Metal Gear: all of Outer Heaven from its tables, taken apart",
                     es="Metal Gear: Outer Heaven entero desde sus tablas, desmontado"),
         resumen=dict(
             en="Konami's 1987 MSX2 cartridge, 100% explained and commented to "
                "46.8%. The 235 rooms in 9 zones with their lifts and doors, Snake, "
                "the 64 actor types, Metal Gear and the Hind D drawn from the ROM; "
                "the rooms match Manuel Pazos's reference images, thank you, "
                "Manuel. And five passwords in the pause, tape saving, what each "
                "item does and the order of the sixteen bombs.",
             es="El cartucho MSX2 de Konami de 1987, explicado al 100 % y "
                "comentado al 46,8 %. Las 235 salas en 9 zonas con sus ascensores "
                "y sus puertas, Snake, los 64 tipos de actor, Metal Gear y el Hind "
                "D dibujados desde la ROM; las salas casan con las imágenes de "
                "referencia de Manuel Pazos, gracias, Manuel. Y cinco claves en la "
                "pausa, la cinta, lo que hace cada objeto y el orden de las "
                "dieciséis bombas."),
    ),
    dict(id="synthesizer", clave="synthesizer",
         clase="nuevo", fecha="2026-10-07T11:52:13+02:00",
         titulo=dict(en="Konami's Synthesizer: a synthesizer inside the Z80, taken apart",
                     es="Konami's Synthesizer: un sintetizador dentro del Z80, desmontado"),
         resumen=dict(
             en="Konami's 1986 cartridge is not a game: it computes every note "
                "sample by sample and plays it through an 8-bit DAC. 100% "
                "explained and commented to 43.6%; the seven screens and the "
                "sixteen TONE EDITs drawn from the ROM and checked against openMSX, "
                "the engine written anew byte for byte, the pitch as a loop of "
                "cycles, the noise from the BIOS, and the tape of seven SAMPs that "
                "came with it.",
             es="El cartucho de Konami de 1986 no es un juego: calcula cada nota "
                "muestra a muestra y la toca por un DAC de 8 bits. Explicado al "
                "100 % y comentado al 43,6 %; las siete pantallas y los dieciséis "
                "TONE EDIT dibujados desde la ROM y cotejados contra openMSX, el "
                "motor escrito de nuevo byte a byte, la altura como un bucle de "
                "ciclos, el ruido que sale de la BIOS y la cinta de siete SAMP que "
                "venía con él."),
    ),
    dict(id="rastan", clave="rastan",
         clase="nuevo", fecha="2026-10-04T20:42:10+02:00",
         titulo=dict(en="Rastan Saga: seven rounds, 255 screens and a dragon that is skipped, taken apart",
                     es="Rastan Saga: siete rondas, 255 pantallas y un dragón que se salta, desmontado"),
         resumen=dict(
             en="Taito's 1988 MSX2 cartridge, 100% explained and commented to "
                "46.1%. The seven rounds with their enemies and bosses, Rastan in "
                "his three layers and the 37 actor types, drawn from the ROM and "
                "checked against openMSX; plus the dragon stage the game skips, "
                "an ending it never draws and a test cheat in the header.",
             es="El cartucho MSX2 de Taito de 1988, explicado al 100 % y "
                "comentado al 46,1 %. Las siete rondas con sus enemigos y sus "
                "jefes, Rastan en sus tres capas y los 37 tipos de actor, "
                "dibujados desde la ROM y cotejados contra openMSX; y la fase del "
                "dragón que el juego se salta, un final que no pinta y un truco "
                "de pruebas en la cabecera."),
    ),
    dict(id="galious-yamanooto-esc", clave="galious-yamanooto",
         otras=["npackr"],
         clase="actualiza", fecha="2026-10-04T13:40:00+02:00",
         enlace="https://antxiko.github.io/Galious-Yamanooto-Patch/",
         titulo=dict(en="The Maze of Galious on the Yamanooto: ESC leaves the load menu",
                     es="The Maze of Galious en el Yamanooto: ESC sale del menú de carga"),
         resumen=dict(
             en="With no slot saved there was no way out of the load menu but "
                "switching off (reported on real hardware). Now ESC goes back to "
                "the title, in the original and the Enhanced, also in nPackR 1.7.5.",
             es="Sin ningún hueco grabado no había forma de salir del menú de carga "
                "más que apagando (lo reportaron en hardware real). Ahora ESC vuelve "
                "al título, en el original y en el Enhanced, también en nPackR 1.7.5."),
    ),
    dict(id="galious-enhanced-yamanooto", clave="galious-yamanooto",
         otras=["npackr"],
         clase="actualiza", fecha="2026-10-04T12:36:00+02:00",
         enlace="https://antxiko.github.io/Galious-Yamanooto-Patch/",
         titulo=dict(en="The Maze of Galious Enhanced also saves on the Yamanooto",
                     es="The Maze of Galious Enhanced también graba en el Yamanooto"),
         resumen=dict(
             en="bladeba's Enhanced (MSX2) gets the same three save slots in the "
                "cartridge's flash, on its own or inside nPackR 1.7.4. Both patches "
                "now come as IPS too.",
             es="El Enhanced de bladeba (MSX2) tiene los mismos tres huecos de "
                "partida en la flash del cartucho, suelto o dentro de nPackR 1.7.4. "
                "Los dos parches vienen ahora también como IPS."),
    ),
    dict(id="portada-por-secciones", clave="npackr",
         otras=["openmsxnet", "msx-net-transfer", "mhexditor", "msxjuaneditor",
                "roomsniffer", "morse328p", "tinytetrisvs", "tetrisgg", "ocfs",
                "mysticbbsgames", "msxon"],
         clase="nuevo", fecha="2026-10-04T11:05:39+02:00",
         enlace="https://antxiko.github.io/",
         titulo=dict(en="The front page, by sections: utilities, games and MSXon",
                     es="La portada, por secciones: utilidades, juegos y MSXon"),
         resumen=dict(
             en="Each section has its own page. In come nPackR, openMSXnet, "
                "msx-net-transfer, mHEXditor, MSXJuanEditor, RoOmSniFfeR, MORSE328p, "
                "Tiny Tetris VS, Tetris GG, OpenComputerFutbolSimulator, "
                "MysticBBSGames and MSXon.",
             es="Cada sección tiene su página. Entran nPackR, openMSXnet, "
                "msx-net-transfer, mHEXditor, MSXJuanEditor, RoOmSniFfeR, MORSE328p, "
                "Tiny Tetris VS, Tetris GG, OpenComputerFutbolSimulator, "
                "MysticBBSGames y MSXon."),
    ),
    dict(id="npackr-1-7-3", clave="npackr",
         clase="actualiza", fecha="2026-10-04T09:37:05+02:00",
         enlace="https://github.com/antxiko/msx-yamanooto-npackr/releases/tag/v1.7.3",
         titulo=dict(en="nPackR 1.7.3: The Maze of Galious saves to the flash",
                     es="nPackR 1.7.3: The Maze of Galious graba en la flash"),
         resumen=dict(
             en="The GUI patches Galious when you drop it in, like the Metal Gears: "
                "three save slots in the cartridge's flash instead of the password.",
             es="La GUI parchea el Galious al soltarlo, como los Metal Gear: tres "
                "huecos de partida en la flash del cartucho en vez de la contraseña."),
    ),
    dict(id="galious-yamanooto-en-un-msx-real", clave="galious-yamanooto",
         clase="actualiza", fecha="2026-10-03T21:23:23+02:00",
         titulo=dict(en="The Maze of Galious on the Yamanooto, tested on a real MSX",
                     es="The Maze of Galious en el Yamanooto, probado en un MSX real"),
         resumen=dict(
             en="pabibiris tested the save patch on a real MSX with a real "
                "Yamanooto and approves it.",
             es="pabibiris ha probado el parche de las partidas en un MSX real "
                "con un Yamanooto real y lo da por bueno."),
    ),
    dict(id="yamanooto-sin-menu", clave="galious-yamanooto",
         otras=["metalgear-yamanooto", "metalgear2-yamanooto"],
         clase="actualiza", fecha="2026-10-03T21:08:11+02:00",
         enlace="https://antxiko.github.io/#patches",
         titulo=dict(en="The Yamanooto patches boot on their own, with no menu",
                     es="Los parches del Yamanooto arrancan solos, sin menú"),
         resumen=dict(
             en="The image each one builds no longer carries nPackR's menu: the "
                "game goes at the start of the flash and boots straight away. "
                "Galious and Metal Gear now switch banks through the Konami SCC "
                "registers, the mode a Yamanooto starts in.",
             es="La imagen que monta cada uno ya no lleva el menú de nPackR: el "
                "juego va al principio de la flash y arranca directamente. "
                "Galious y Metal Gear cambian de banco con los registros Konami "
                "SCC, el modo con el que arranca el Yamanooto."),
    ),
    dict(id="partidas-en-el-yamanooto", clave="galious-yamanooto",
         otras=["metalgear-yamanooto", "metalgear2-yamanooto"],
         clase="nuevo", fecha="2026-10-03T20:33:16+02:00",
         enlace="https://antxiko.github.io/#patches",
         titulo=dict(en="Saves on the Yamanooto: Galious, Metal Gear and Metal Gear 2",
                     es="Partidas en el Yamanooto: Galious, Metal Gear y Metal Gear 2"),
         resumen=dict(
             en="Three patches that save the game to the cartridge&rsquo;s flash "
                "instead of to a password, a tape or the Game Master 2. Each one "
                "builds, from your own ROM, the image ready to flash.",
             es="Tres parches que guardan la partida en la flash del cartucho en "
                "vez de en contraseña, cinta o Game Master 2. Cada uno monta, con "
                "tu ROM, la imagen lista para grabar."),
    ),
    dict(id="galious", clave="galious",
         clase="nuevo", fecha="2026-10-03T18:39:57+02:00",
         titulo=dict(en="The Maze of Galious: the castle, ten worlds and 321 rooms, taken apart",
                     es="The Maze of Galious: el castillo, diez mundos y 321 salas, desmontado"),
         resumen=dict(
             en="Konami's 1987 MSX cartridge (Knightmare II), 100% explained and "
                "commented to 40.1%. All 321 rooms laid out by their neighbours, "
                "the ten bosses, Popolon and Aphrodite, the items and the shops, "
                "drawn from the ROM and checked against openMSX down to zero; "
                "plus ZEUS in the pause, the cup on F2 and the black rooms that "
                "are hints and shops.",
             es="El cartucho MSX de Konami de 1987 (Knightmare II), explicado al "
                "100 % y comentado al 40,1 %. Las 321 salas colocadas por sus "
                "vecinas, los diez jefes, Popolon y Afrodita, los objetos y las "
                "tiendas, dibujados desde la ROM y cotejados contra openMSX a "
                "cero; y ZEUS en la pausa, la taza de F2 y las salas negras que "
                "son pistas y tiendas."),
    ),
    dict(id="goemon-124-pantallas", clave="goemon",
         clase="actualiza", fecha="2026-10-02T15:32:53+02:00",
         titulo=dict(en="Ganbare Goemon!: 124 different screens, not 1,608",
                     es="Ganbare Goemon!: 124 pantallas distintas, no 1.608"),
         resumen=dict(
             en="Errata: 1,608 is the number of cells across the 49 areas; each "
                "area's grid (0x600C) reuses its screens, and there are 124 "
                "different ones.",
             es="Errata: 1.608 son las casillas de las 49 zonas; la rejilla de "
                "cada zona (0x600C) reutiliza sus pantallas, y distintas hay "
                "124."),
    ),
    dict(id="goemon", clave="goemon",
         clase="nuevo", fecha="2026-10-02T15:14:33+02:00",
         titulo=dict(en="Ganbare Goemon!: 49 areas, 21 interiors and 42 secret passages, taken apart",
                     es="Ganbare Goemon!: 49 zonas, 21 interiores y 42 pasadizos secretos, desmontado"),
         resumen=dict(
             en="Konami's 1987 MSX2 cartridge, 100% explained and commented to "
                "42.5%. The seven stages street by street, the interiors with "
                "their prices, the enemies and the 42 first-person secret "
                "passages drawn from the ROM and checked against openMSX down "
                "to zero; plus the password keywords, the pause words and the "
                "stage menu that shows up with Q*bert or the Game Master.",
             es="El cartucho MSX2 de Konami de 1987, explicado al 100 % y "
                "comentado al 42,5 %. Las siete fases calle a calle, los "
                "interiores con sus precios, los enemigos y los 42 pasadizos "
                "secretos en primera persona, dibujados desde la ROM y "
                "cotejados contra openMSX a cero; y las claves de la "
                "contrase&ntilde;a, las palabras de la pausa y el men&uacute; de "
                "fases que sale con Q*bert o el Game Master."),
    ),
    dict(id="dunkshot-msx2", clave="dunkshot-msx2", clase="nuevo",
         fecha="2026-10-02T08:40:00+02:00",
         titulo=dict(en="Dunk Shot gets its own MSX2 patch repository",
                     es="El parche MSX2 de Dunk Shot, con repositorio propio"),
         resumen=dict(
             en="The patch that takes the flicker away on an MSX2 now has its "
                "own repository and website, in the patches section: the IPS, "
                "the tool that builds it, the probe that measures it and how "
                "the game shares its sprites out. 66.7 sprites not drawn per "
                "frame on an MSX, 1.7 on the NMS 8250. Tested in openMSX; "
                "nobody has run it on real hardware yet.",
             es="El parche que quita el parpadeo en un MSX2 tiene ya repositorio "
                "y web propios, en la sección de parches: el IPS, la herramienta "
                "que lo genera, la sonda que lo mide y cómo reparte el juego sus "
                "sprites. 66,7 sprites sin pintar por cuadro en un MSX, 1,7 en "
                "el NMS 8250. Probado en openMSX; nadie lo ha pasado aún por una "
                "máquina real.")),
    dict(id="dunkshot-el-parche-msx2", clave="dunkshot",
         clase="actualiza", fecha="2026-10-02T08:30:00+02:00",
         enlace="https://antxiko.github.io/DunkShot-disassembly/THE-MSX2-PATCH.html",
         titulo=dict(en="Dunk Shot: a 164-byte patch takes the flicker away on an MSX2",
                     es="Dunk Shot: un parche de 164 bytes quita el parpadeo en un MSX2"),
         resumen=dict(
             en="The V9938 draws eight sprites per line instead of four, so "
                "the game no longer needs to share the players out: SCREEN 4, "
                "the sprite colour table at 0x3C00 and the attributes at "
                "0x3E00, in the filler and three orphan routines of the "
                "cartridge. Measured in openMSX over thirty seconds of a "
                "match: from 66.7 sprites not drawn per frame to 1.7. The "
                "same file still plays on an MSX1 as the original.",
             es="El V9938 pinta ocho sprites por línea en vez de cuatro, así "
                "que el juego ya no tiene que repartir a los jugadores: "
                "SCREEN 4, la tabla de colores de sprite en 0x3C00 y los "
                "atributos en 0x3E00, en el relleno y tres rutinas huérfanas "
                "del cartucho. Medido en openMSX sobre treinta segundos de "
                "partido: de 66,7 sprites sin pintar por cuadro a 1,7. El "
                "mismo fichero sigue jugándose en un MSX1 como el original.")),
    dict(id="dunkshot", clave="dunkshot",
         clase="nuevo", fecha="2026-10-01T19:46:17+02:00",
         titulo=dict(en="Dunk Shot: a 56-column court behind a 32-column window, taken apart",
                     es="Dunk Shot: una pista de 56 columnas tras una ventana de 32, desmontado"),
         resumen=dict(
             en="HAL Laboratory's three-on-three basketball for MSX, 100% "
                "explained and commented to 43.2%. The whole court in its three "
                "colours, the 160 poses of four sprites and six screens drawn "
                "from the ROM and checked against openMSX. The flicker is a "
                "deliberate alternation of the sprite order, the computer teams are "
                "generated by level and a team is saved to tape as a BSAVE.",
             es="El baloncesto de tres contra tres de HAL Laboratory para MSX, "
                "explicado al 100 % y comentado al 43,2 %. La pista entera en "
                "sus tres colores, las 160 poses de cuatro sprites y seis "
                "pantallas dibujadas desde la ROM y cotejadas contra openMSX. "
                "El parpadeo es una alternancia del orden de los sprites hecha a "
                "propósito, los equipos de la máquina se fabrican por nivel y "
                "un equipo se graba en cinta como un BSAVE.")),
    dict(id="hinotori-los-jefes-medidos-y-el-fenix", clave="hinotori",
         clase="actualiza", fecha="2026-09-30T23:30:00+02:00",
         titulo=dict(en="Hinotori: the room bosses checked in openMSX, and the phoenix's message",
                     es="Hinotori: los jefes de las salas, cotejados en openMSX, y el mensaje del fénix"),
         resumen=dict(
             en="Going into each of the six rooms in openMSX, the VRAM holds "
                "exactly the boss drawn from the ROM, and none of the unused "
                "figures; the stage-4 room has no boss. In the last room the "
                "phoenix appears: to fight the demon you need five heart "
                "jewels.",
             es="Entrando en cada una de las seis salas en openMSX, la VRAM "
                "lleva justo el jefe dibujado desde la ROM y ninguna de las "
                "figuras sin cargar; la sala de la fase 4 no tiene jefe. En la "
                "última sala sale el fénix: para luchar contra el demonio "
                "hacen falta cinco joyas del corazón.")),
    dict(id="hinotori-otra-version-de-cinco-jefes", clave="hinotori",
         clase="actualiza", fecha="2026-09-30T23:00:00+02:00",
         titulo=dict(en="Hinotori: the unused figures are another version of five bosses",
                     es="Hinotori: las figuras sin cargar son otra versión de cinco jefes"),
         resumen=dict(
             en="Correction: the figures published as used by nobody are, "
                "five of them, bosses of the game drawn another way: the "
                "beast, the one-eyed monster, the face, the demon and a "
                "warrior with several arms, found in 768 more bytes. Not one "
                "sprite in common with the ones the rooms load; now each one "
                "is shown next to its boss.",
             es="Corrección: de las figuras publicadas como de nadie, cinco "
                "son jefes del juego dibujados de otra manera: la bestia, el "
                "monstruo de un ojo, la cara, el demonio y un guerrero de "
                "varios brazos, sacado de otros 768 bytes. Ni un sprite en "
                "común con los que cargan las salas; ahora cada una sale al "
                "lado de su jefe.")),
    dict(id="hinotori-seis-figuras-y-los-mapas", clave="hinotori",
         clase="actualiza", fecha="2026-09-30T21:00:00+02:00",
         titulo=dict(en="Hinotori: six figures nobody uses, and the maps put right",
                     es="Hinotori: seis figuras que no usa nadie, y los mapas corregidos"),
         resumen=dict(
             en="Eighteen compressed strips that no list in the cartridge "
                "names, opened: a hunched beast, a one-eyed monster, a face, "
                "a 32x48 demon and a small warrior, none of them in the game. "
                "And the stage maps had the four rows of each block upside "
                "down: fixed, and the check against openMSX now looks at the "
                "order of the rows.",
             es="Dieciocho tiras comprimidas que no nombra ninguna lista del "
                "cartucho, abiertas: una bestia jorobada, un monstruo de un "
                "ojo, una cara, un demonio de 32x48 y un guerrero pequeño, "
                "ninguno en el juego. Y los mapas de las fases llevaban las "
                "cuatro filas de cada bloque del revés: corregido, y el cotejo "
                "con openMSX ahora mira el orden de las filas.")),
    dict(id="hinotori", clave="hinotori",
         clase="nuevo", fecha="2026-09-30T17:24:33+02:00",
         titulo=dict(en="Hinotori: the Firebird and its seventeen passwords, taken apart",
                     es="Hinotori: el pájaro de fuego y sus diecisiete contraseñas, desmontado"),
         resumen=dict(
             en="The third MSX2 in the series, 100% explained and commented to "
                "40.4%. The six stages, their rooms and the gates that join "
                "them, Gao and the enemies drawn from the ROM and checked in "
                "openMSX. With King Kong 2 next to it, it boots King Kong 2 "
                "and saves its game; fifteen of the seventeen cheats tried in "
                "play.",
             es="El tercer MSX2 de la serie, explicado al 100 % y comentado al "
                "40,4 %. Las seis fases, sus salas y las puertas que las unen, "
                "Gao y los bichos dibujados desde la ROM y cotejados en "
                "openMSX. Con King Kong 2 al lado, arranca King Kong 2 y le "
                "graba la partida; quince de los diecisiete trucos probados "
                "jugando.")),
    dict(id="qbert-el-visor-de-patrones", clave="qbert",
         clase="actualiza", fecha="2026-09-30T13:30:00+02:00",
         titulo=dict(en="Q*bert: the pattern viewer nobody calls, run",
                     es="Q*bert: el visor de patrones que no llama nadie, ejecutado"),
         resumen=dict(
             en="The twelve pieces of code the game never runs, run one by one "
                "in openMSX. The best one is a development tool left in the "
                "ROM: it fills the screen with the numbers 0 to 255 and shows "
                "every loaded tile. Built from the ROM and checked, zero bytes "
                "different.",
             es="Los doce trozos de c\u00f3digo que el juego no ejecuta nunca, "
                "ejecutados uno a uno en openMSX. El mejor es una herramienta de "
                "desarrollo que se qued\u00f3 en la ROM: llena la pantalla con los "
                "n\u00fameros 0 a 255 y ense\u00f1a todos los tiles cargados. "
                "Montado desde la ROM y cotejado, a cero bytes.")),
    dict(id="qbert", clave="qbert",
         clase="nuevo", fecha="2026-09-30T12:00:00+02:00",
         titulo=dict(en="Q*bert: cubes that roll like dice, taken apart",
                     es="Q*bert: cubos que ruedan como dados, desmontado"),
         resumen=dict(
             en="Konami's MSX Q*bert, 100% explained and commented to 78.1%. "
                "The 50 stages, the bonus stage and the duel drawn from the ROM "
                "and checked in openMSX. Five in a row clears a stage, the duel "
                "ends in rock, paper, scissors, and there is a hidden life, "
                "seen in play.",
             es="El Q*bert de Konami para MSX, explicado al 100 % y comentado al "
                "78,1 %. Las 50 fases, la bonificación y el duelo dibujados "
                "desde la ROM y cotejados en openMSX. Cinco en línea acaban la "
                "fase, el duelo se decide a piedra, papel o tijera y hay una "
                "vida escondida, vista jugando.")),
    dict(id="kingkong2", clave="kingkong2",
         clase="nuevo", fecha="2026-09-29T14:29:35+02:00",
         titulo=dict(en="King Kong 2: the island and what it hides, taken apart",
                     es="King Kong 2: la isla y lo que esconde, desmontada"),
         resumen=dict(
             en="The second MSX2 in the series. The 140 screens with their "
                "passages and removable scenery, Mitchel, the 55 enemies and "
                "five bosses painted by the VDP, drawn from the ROM and checked "
                "in openMSX. Three endings, and a level trick seen in play.",
             es="El segundo MSX2 de la serie. Las 140 pantallas con sus "
                "pasadizos y el decorado que se quita, Mitchel, los 55 enemigos "
                "y cinco jefes que pinta el VDP, dibujados desde la ROM y "
                "cotejados en openMSX. Tres finales, y un truco de nivel visto "
                "jugando.")),
    dict(id="vampirekiller-la-tienda-y-el-final", clave="vampirekiller",
         clase="actualiza", fecha="2026-09-28T22:04:33+02:00",
         titulo=dict(en="Vampire Killer: the shop, the old man, the items and the ending",
                     es="Vampire Killer: la tienda, el viejo, los objetos y el final"),
         resumen=dict(
             en="The shop window drawn from the ROM and checked against six "
                "openMSX dumps, zero dots different. The vendor is a hooded old "
                "man whose colour tells what comes. The 29 items with what each "
                "one does, and the ending with its story and its credits, read "
                "from the ROM.",
             es="La ventana de la tienda dibujada desde la ROM y cotejada contra "
                "seis volcados de openMSX, cero puntos distintos. El vendedor es "
                "un viejo encapuchado cuyo color dice lo que toca. Los 29 "
                "objetos con lo que hace cada uno, y el final con su historia y "
                "sus créditos, leídos de la ROM.")),
    dict(id="vampirekiller-los-vendedores", clave="vampirekiller",
         clase="actualiza", fecha="2026-09-28T19:12:12+02:00",
         titulo=dict(en="Vampire Killer: the vendors count hits, and the books set the prices",
                     es="Vampire Killer: los vendedores cuentan golpes, y los libros ponen los precios"),
         resumen=dict(
             en="What a vendor does depends on how many times you hit him, not "
                "on your visits; dying resets the count. The white book makes "
                "the shop cheaper and the red one dearer: full life costs 15, "
                "40 or 80 hearts. Seen in openMSX, one vendor of each class.",
             es="Lo que hace un vendedor depende de cuántas veces se le pega, "
                "no de las visitas; al morir, la cuenta vuelve a cero. El libro "
                "blanco abarata la tienda y el rojo la encarece: la vida llena "
                "cuesta 15, 40 u 80 corazones. Visto en openMSX, un vendedor "
                "de cada clase.")),
    dict(id="vampirekiller", clave="vampirekiller",
         clase="nuevo", fecha="2026-09-28T18:12:53+02:00",
         titulo=dict(en="Vampire Killer: Dracula's castle, taken apart",
                     es="Vampire Killer: el castillo de Drácula, desmontado"),
         resumen=dict(
             en="The first MSX2 in the series. The 156 rooms with what they "
                "hide, Simon, the enemies and the six bosses, drawn from the "
                "ROM and checked in openMSX. There are 33 hidden vendors who "
                "do not always sell.",
             es="El primer MSX2 de la serie. Las 156 habitaciones con lo que "
                "esconden, Simon, los enemigos y los seis jefes, dibujados "
                "desde la ROM y cotejados en openMSX. Hay 33 vendedores "
                "escondidos que no siempre venden.")),
    dict(id="penguinadventure-las-botas", clave="penguinadventure",
         clase="actualiza", fecha="2026-09-28T15:35:08+02:00",
         titulo=dict(en="Penguin Adventure: the red boots do show up",
                     es="Penguin Adventure: las botas rojas sí salen"),
         resumen=dict(
             en="The secrets' prizes were off by one: stage 6 gives the blue "
                "boots and stage 13 the red ones. Checked in openMSX.",
             es="Los premios de los secretos estaban corridos en uno: la fase 6 "
                "da las botas azules y la 13 las rojas. Cotejado en openMSX.")),
    dict(id="penguinadventure-las-tiendas", clave="penguinadventure",
         clase="actualiza", fecha="2026-09-28T11:59:37+02:00",
         titulo=dict(en="Penguin Adventure: the hidden shops and the sixteen items",
                     es="Penguin Adventure: las tiendas escondidas y los dieciséis artículos"),
         resumen=dict(
             en="The three shopkeepers drawn from the tables, each with his "
                "greeting and his farewell: the usual one, the one who charges "
                "double and Santa Claus, who gives one thing away. The sixteen "
                "items with what each one does, read from whoever checks its "
                "flag. Checked against 14 openMSX dumps, zero differences.",
             es="Los tres tenderos dibujados desde las tablas, cada uno con su "
                "saludo y su despedida: el de siempre, el que cobra el doble y "
                "Santa Claus, que regala una cosa. Los dieciséis artículos con "
                "lo que hace cada uno, leído de quien mira su bandera. "
                "Cotejado contra 14 volcados de openMSX, cero diferencias.")),
    dict(id="penguinadventure-el-mapa", clave="penguinadventure",
         clase="actualiza", fecha="2026-09-28T11:06:18+02:00",
         titulo=dict(en="Penguin Adventure: the map before every stage",
                     es="Penguin Adventure: el mapa de antes de cada fase"),
         resumen=dict(
             en="The map before every stage, drawn from its tables and checked "
                "against the emulator, warps included.",
             es="El mapa de antes de cada fase, dibujado desde sus tablas y "
                "cotejado contra el emulador, con los atajos.")),
    dict(id="penguinadventure-la-pelea", clave="penguinadventure",
         clase="actualiza", fecha="2026-09-26T23:16:10+02:00",
         titulo=dict(en="Penguin Adventure: the fight with the dinosaur",
                     es="Penguin Adventure: la pelea con el dinosaurio"),
         resumen=dict(
             en="The fight at the end of every third stage, drawn from the "
                "tables: the four blocks of ice that fall, the dinosaur moving "
                "between five columns and always looking at the penguin, what "
                "it throws, and after twenty hits the ice cracking and the "
                "dinosaur sinking. Also what moves in the scenes: the penguin "
                "walking in, the jump in the good ending, the apple and the "
                "crying. Checked against thousands of openMSX dumps with zero "
                "differences.",
             es="La pelea del final de cada tres fases, dibujada desde las "
                "tablas: los cuatro bloques de hielo que caen, el dinosaurio "
                "que va entre cinco columnas y siempre mira al pingüino, lo que "
                "lanza, y a los veinte aciertos el hielo que se agrieta y el "
                "dinosaurio que se hunde. Y lo que se mueve en las escenas: el "
                "pingüino que entra, el salto del final bueno, la manzana y el "
                "llanto. Cotejado con miles de volcados de openMSX, cero "
                "diferencias.")),
    dict(id="penguinadventure-pingu-en-el-final-malo", clave="penguinadventure",
         clase="actualiza", fecha="2026-09-26T22:14:25+02:00",
         titulo=dict(en="Penguin Adventure: the penguin in the bad ending",
                     es="Penguin Adventure: Pingu en el final malo"),
         resumen=dict(
             en="The drawing of the scenes was missing what is on screen when "
                "the message appears: in the bad ending, the penguin seen from "
                "behind, crying in front of the king, and in the tree, the "
                "apple that has fallen. Now each scene carries exactly the "
                "sprites of a real frame, checked against openMSX with zero "
                "differences, and in the good ending the penguin stands whole "
                "on the carpet.",
             es="Al dibujo de las escenas le faltaba lo que hay en pantalla "
                "cuando sale el mensaje: en el final malo, el pingüino de "
                "espaldas llorando delante del rey, y en el árbol, la manzana "
                "que ha caído. Ahora cada escena lleva justo los sprites de un "
                "cuadro de verdad, cotejados con openMSX con cero diferencias, "
                "y en el final bueno el pingüino sale entero sobre la "
                "alfombra.")),
    dict(id="penguinadventure-arbol-y-finales", clave="penguinadventure",
         clase="actualiza", fecha="2026-09-26T12:09:59+02:00",
         titulo=dict(en="Penguin Adventure: the tree and the two endings",
                     es="Penguin Adventure: el árbol y los dos finales"),
         resumen=dict(
             en="The three scenes after stages 12 and 24, drawn from the "
                "tables: the tree halfway through and the good and the bad "
                "endings, with their messages. The screens are painted from "
                "the middle outwards, and in the bad ending a piece of fifty "
                "bytes takes the princess's place. Checked against openMSX: "
                "zero differences.",
             es="Las tres escenas de después de las fases 12 y 24, dibujadas "
                "desde las tablas: el árbol de la mitad del camino y el final "
                "bueno y el malo, con sus mensajes. Las pantallas se pintan del "
                "centro hacia fuera, y en el final malo una pieza de cincuenta "
                "bytes ocupa el sitio de la princesa. Cotejadas con openMSX: "
                "cero diferencias.")),
    dict(id="penguinadventure-atajos-y-tiendas", clave="penguinadventure",
         clase="actualiza", fecha="2026-09-26T12:00:43+02:00",
         titulo=dict(en="Penguin Adventure: the six warps and the 41 hidden shops",
                     es="Penguin Adventure: los seis atajos y las 41 tiendas escondidas"),
         resumen=dict(
             en="Backdrop 9 is the WARP: a flagged crevasse and pressing down "
                "take you from stage 1 to 6, 6 to 9, 9 to 12, 13 to 15, 15 to "
                "18 and 18 to 21, all six measured in openMSX. Other crevasses "
                "hide 41 shops: 18 usual, 20 that charge double and 3 with "
                "Santa Claus, who gives one item away. And a correction: space "
                "is reached by touching what flies across, not through a "
                "crevasse.",
             es="El decorado 9 es el WARP: una grieta marcada y pulsar abajo "
                "llevan de la fase 1 a la 6, de la 6 a la 9, de la 9 a la 12, de "
                "la 13 a la 15, de la 15 a la 18 y de la 18 a la 21, medidos los "
                "seis en openMSX. Otras grietas esconden 41 tiendas: 18 "
                "normales, 20 que cobran el doble y 3 de Santa Claus, que regala "
                "una cosa. Y una corrección: al espacio se sube tocando lo que "
                "cruza volando, no por una grieta.")),
    dict(id="penguinadventure-desde-las-tablas", clave="penguinadventure",
         clase="actualiza", fecha="2026-09-26T11:35:24+02:00",
         titulo=dict(en="Penguin Adventure: everything on screen, drawn from the tables",
                     es="Penguin Adventure: lo que sale en pantalla, dibujado desde las tablas"),
         resumen=dict(
             en="The penguin in its poses and terrains, the ten creatures, the "
                "dinosaur that closes every third stage, space with its "
                "meteorites and winged fish, the backdrops built whole and the "
                "twenty-four stages of each LEVEL walked step by step from "
                "their four scripts. All checked against openMSX: seven tests, "
                "zero differences. The stage diagram and the black-and-white "
                "sprite sheets are gone.",
             es="El pingüino en sus poses y terrenos, los diez bichos, el "
                "dinosaurio que cierra cada tres fases, el espacio con sus "
                "meteoritos y sus peces con alas, los decorados montados "
                "enteros y las veinticuatro fases de cada LEVEL andadas paso a "
                "paso desde sus cuatro guiones. Todo cotejado con openMSX: "
                "siete pruebas, cero diferencias. Fuera el esquema de fases y "
                "las hojas de sprites en blanco y negro.")),
    dict(id="magicaltree-nueve-fases", clave="magicaltree",
         clase="actualiza", fecha="2026-09-26T10:12:08+02:00",
         titulo=dict(en="Magical Tree: the nine stages side by side",
                     es="Magical Tree: las nueve fases, una al lado de otra"),
         resumen=dict(
             en="The nine whole trees, standing on the ground and drawn from "
                "each stage's script, now open the home page gallery and the "
                "stages section of The game; each one is still there full "
                "size.",
             es="Los nueve árboles enteros, apoyados en el suelo y dibujados "
                "desde el guion de cada fase, abren ahora la galería de la "
                "portada y la sección de las fases de El juego; cada uno sigue "
                "ahí a tamaño completo.")),
    dict(id="magicaltree-castillo", clave="magicaltree",
         clase="actualiza", fecha="2026-09-25T22:50:31+02:00",
         titulo=dict(en="Magical Tree: the castle, drawn right",
                     es="Magical Tree: el castillo, bien dibujado"),
         resumen=dict(
             en="The castle and the tree painted between stages were drawn "
                "with their columns left to right, and the cartridge paints "
                "them from the middle outwards: the castle came out "
                "scrambled. Now each column goes where 0x7629 puts it, the "
                "tree takes the colours of the stage that starts, and the "
                "castle carries its windows with the two characters and the "
                "CONGRATULATIONS sign. Checked against openMSX in nine dumps: "
                "0 bytes different.",
             es="El castillo y el árbol que se pinta entre fases estaban "
                "dibujados con las columnas de izquierda a derecha, y el "
                "cartucho los pinta del centro hacia fuera: el castillo salía "
                "revuelto. Ahora cada columna va donde la pone 0x7629, el "
                "árbol lleva los colores de la fase que empieza y el castillo "
                "sus ventanas con los dos personajes y el rótulo "
                "CONGRATULATIONS. Cotejado contra openMSX en nueve volcados: "
                "0 bytes distintos.")),
    dict(id="comicbakery", clave="comicbakery", clase="nuevo",
         fecha="2026-09-25T21:31:15+02:00"),
    dict(id="magicaltree", clave="magicaltree", clase="nuevo",
         fecha="2026-09-25T21:08:29+02:00"),
    dict(id="circus-pista-desde-las-tablas", clave="circus",
         clase="actualiza", fecha="2026-09-25T19:53:22+02:00",
         titulo=dict(en="Circus Charlie: the ring, drawn from the tables",
                     es="Circus Charlie: la pista, dibujada desde las tablas"),
         resumen=dict(
             en="The five pictures of the acts, with Charlie, his animal and "
                "the obstacles, no longer come from running the cartridge: "
                "tools/pista.py rewrites the game frame from the cartridge's "
                "own tables, moving objects, poses and start-ups, and against "
                "43 openMSX dumps it gives zero bytes of RAM and VRAM "
                "different.",
             es="Las cinco imágenes de las atracciones, con Charlie, su animal "
                "y los obstáculos, ya no salen de ejecutar el cartucho: "
                "tools/pista.py reescribe el cuadro de partida desde las "
                "tablas del propio cartucho, móviles, poses y arranques, y "
                "contra 43 volcados de openMSX da cero bytes de RAM y VRAM "
                "distintos.")),
    dict(id="circus", clave="circus", clase="nuevo",
         fecha="2026-09-25T15:49:33+02:00"),
    dict(id="goonies-issue3-el-mapa", clave="goonies",
         clase="actualiza", fecha="2026-09-24T18:33:28+02:00",
         titulo=dict(en="The Goonies: the map section, redone",
                     es="The Goonies: la sección del mapa, rehecha"),
         resumen=dict(
             en="As theNestruo asked in issue #3: the four rooms of each level "
                "drawn touching, with no caption between them; the cages open, "
                "showing the friend or the potion, with their padlocks on; "
                "under each level only what the picture cannot say, the keys, "
                "what each cage holds, which item is hidden and where each "
                "skull door leads; and the five round minimaps at 1:1, with "
                "the lines behind the levels. On the way: the hidden item's "
                "index matches the inventory table for all 23, and the caged "
                "friends add up to seven per round, which is what the exit "
                "door asks for.",
             es="Como pedía theNestruo en el issue #3: las cuatro salas de "
                "cada nivel pegadas, sin rótulo en medio; las jaulas abiertas, "
                "enseñando al amigo o el frasco, con sus candados; debajo de "
                "cada nivel solo lo que el dibujo no dice, las llaves, qué "
                "guarda cada jaula, cuál es el objeto escondido y a dónde "
                "lleva cada puerta de calavera; y los cinco minimapas de ronda "
                "a 1:1, con las rayas por detrás de los niveles. Por el "
                "camino: el índice del objeto escondido casa con la tabla del "
                "inventario en los 23, y los amigos enjaulados suman siete por "
                "ronda, justo los que pide la puerta de salida.")),
    dict(id="knightmare-issue1-bloques", clave="knightmare",
         clase="actualiza", fecha="2026-09-24T13:38:11+02:00",
         titulo=dict(en="Knightmare: the eight maps with their blocks",
                     es="Knightmare: los ocho mapas con sus bloques"),
         resumen=dict(
             en="What theNestruo asked for in issue #1: a second drawing of "
                "each of the eight maps with the 356 blocks of the stage lists "
                "on it, each showing what it drops, a life, 500 points, a bomb, "
                "a freeze, a grey block that walls the way, the EXIT sign that "
                "warps to another stage, a bridge or a side passage, with a "
                "white frame for the visible ones and a dotted magenta one for "
                "the hidden. Their row was measured in the emulator, not "
                "deduced: 220 minus the scroll counter.",
             es="Lo que pedía theNestruo en el issue #1: un segundo dibujo de "
                "cada uno de los ocho mapas con los 356 bloques de las listas "
                "de fase encima, cada uno enseñando lo que suelta, una vida, "
                "500 puntos, una bomba, una congelación, un bloque gris que "
                "cierra el paso, el cartel EXIT que salta a otra fase, un "
                "puente o un pasadizo lateral, con marco blanco los visibles y "
                "punteado magenta los escondidos. Su fila se midió en el "
                "emulador, no se dedujo: 220 menos el contador del "
                "desplazamiento.")),
    dict(id="yiearkungfu2-issue2-oleadas", clave="yiearkungfu2",
         clase="actualiza", fecha="2026-09-24T11:28:16+02:00",
         titulo=dict(en="Yie Ar Kung-Fu II: the twelve wave screens, and a "
                        "mirror that was not one",
                     es="Yie Ar Kung-Fu II: las doce pantallas de oleadas, y un "
                        "espejo que no lo era"),
         resumen=dict(
             en="theNestruo doubted, in issue #2, that the fight screens were "
                "built by mirroring, and he was right: measured pixel by "
                "pixel, 119, 102, 40 and 128 of the 304 pairs of cells differ "
                "in the four sceneries. And the twelve wave screens before "
                "each boss are now drawn from the ROM and checked against the "
                "emulator to zero bytes: they are the fight screen's own "
                "bands, reordered per stage, and nothing scrolls inside a "
                "screen.",
             es="theNestruo dudaba, en el issue #2, de que las pantallas de "
                "combate se montaran por espejo, y tenía razón: medidas píxel "
                "a píxel, en los cuatro decorados difieren 119, 102, 40 y 128 "
                "de las 304 parejas de casillas. Y las doce pantallas de "
                "oleadas de antes de cada jefe ya están dibujadas desde la ROM "
                "y cotejadas contra el emulador a cero bytes: son las bandas "
                "de la propia pantalla de combate, reordenadas por fase, y "
                "dentro de una pantalla no se desplaza nada.")),
    dict(id="twinbee-issue1-mapas", clave="twinbee",
         clase="actualiza", fecha="2026-09-22T16:15:36+02:00",
         titulo=dict(en="Twin Bee: the maps were wrong, and so was the "
                        "background",
                     es="Twin Bee: los mapas estaban mal, y el fondo también"),
         resumen=dict(
             en="theNestruo saw holes in the stage 5 shadows (issue #1) and "
                "the fault was in the drawing, not in the cartridge: the "
                "1,761-row strip carries the five stages one after another and "
                "each map was painted whole with its own tiles; and in play "
                "the VDP's register 7 is 0xE0, so the transparent tile is "
                "black, not blue. Redrawn per stage on a black background, and "
                "checked in the emulator: the shadow is solid.",
             es="theNestruo vio huecos en las sombras de la fase 5 (issue #1) "
                "y el fallo estaba en el dibujo, no en el cartucho: la tira de "
                "1.761 filas lleva las cinco fases seguidas y cada mapa se "
                "pintaba entera con sus propias casillas; y en partida el "
                "registro 7 del VDP vale 0xE0, así que la casilla transparente "
                "es negra, no azul. Redibujados por fase sobre fondo negro, y "
                "comprobado en el emulador: la sombra es maciza.")),
    dict(id="hypersports1-issue2-banador", clave="hypersports1",
         clase="actualiza", fecha="2026-09-22T14:32:00+02:00",
         titulo=dict(en="Hyper Sports 1: the athlete's swimsuit, and a pose "
                        "cut by the bar",
                     es="Hyper Sports 1: el bañador del atleta, y una pose "
                        "cortada por la barra"),
         resumen=dict(
             en="theNestruo was right in issue #2: the swimsuit is not in the "
                "drawing scripts. Only in the diving event, 0x63E8 swaps "
                "sprites 0-1 with 2-3 in the buffer, so the two yellow pieces "
                "come to the front and cover the shirt and the boots; the "
                "pool's VRAM dump confirms it. And pose 40 carries two "
                "transparent columns so the post of the horizontal bar shows "
                "through the athlete, so it now sits on the real scenery. New "
                "plates, and tests that check the athlete of each VRAM dump "
                "against the ROM pixel by pixel.",
             es="theNestruo tenía razón en el issue #2: el bañador no está en "
                "los guiones de dibujo. Solo en los saltos de trampolín, "
                "0x63E8 permuta los sprites 0-1 con los 2-3 en el búfer, y así "
                "las dos piezas amarillas pasan delante y tapan la camiseta y "
                "las botas; el volcado de VRAM de la piscina lo confirma. Y la "
                "pose 40 lleva dos columnas transparentes para que el poste de "
                "la barra fija asome a través del atleta, así que ahora va "
                "sobre el decorado real. Láminas nuevas, y tests que cotejan "
                "el atleta de cada volcado de VRAM contra la ROM píxel a "
                "píxel.")),
    dict(id="mahjong-en-tecla4", clave="mahjong-en",
         clase="actualiza", fecha="2026-09-20T11:13:18+02:00",
         titulo=dict(en="Mahjong Dojo's English patch: key 4 goes straight to the tutorial",
                     es="El parche del Mahjong Dojo: la tecla 4 lleva directa al tutorial"),
         resumen=dict(
             en="The title menu gains a fourth line, 4-key TUTORIAL, so nobody "
                "has to sit through the demo hand. And two faults in the "
                "tutorial's tiles are gone: the twenty it took for granted were "
                "the opponent's set, rotated 180 degrees, and the empty slot's "
                "tile numbers were the list interpreter's control codes, which "
                "cut the bottom row off every tile behind a gap. Both proved in "
                "bytes and verified in the emulator, slide by slide.",
             es="El menú del título gana una cuarta línea, 4-key TUTORIAL, para "
                "no tener que esperar a que el demo juegue su mano. Y fuera dos "
                "fallos en las fichas del tutorial: las veinte que daba por "
                "cargadas eran las del rival, giradas 180 grados, y los números "
                "de celda del hueco vacío eran los códigos de control del "
                "intérprete de listas, que cortaban la fila de abajo a toda "
                "ficha detrás de un hueco. Los dos, demostrados en bytes y "
                "comprobados en el emulador diapositiva a diapositiva.",
         )),
    dict(id="warinmiddleearth-semana-del-cartucho", clave="warinmiddleearth-patch",
         clase="actualiza", fecha="2026-09-18T18:27:11+02:00",
         enlace="https://github.com/antxiko/WarinMiddleEarth-MSX-Patch",
         titulo=dict(en="War in Middle Earth: a week inside the cartridge",
                     es="War in Middle Earth: una semana dentro del cartucho"),
         resumen=dict(
             en="Twenty-seven changes published between the 11th and the 18th: "
                "the three loading pictures and the end screens moved into ROM "
                "and compressed with ZX0, a map of what lives in each stretch "
                "of the 64 KB of RAM, the near view drawn through the name "
                "table and the cursor turned into a sprite (from 3.2 to 43 "
                "turns a second), the general map drawn in 0.7 seconds instead "
                "of 3.9, the battle refreshing only what changes, a troop "
                "strength bug in battle fixed after being wrong since 1988, "
                "Gollum made a hobbit, two more heroes, Tom Bombadil and "
                "Radagast, every unit on the map marked with the Ring, and the "
                "pre-battle screen at human speed. The patch's website still "
                "describes the cartridge as it was on the 10th; the repository "
                "has all of it.",
             es="Veintisiete cambios publicados entre el 11 y el 18: las tres "
                "imágenes de carga y las pantallas finales pasan a la ROM "
                "comprimidas con ZX0, un mapa de qué vive en cada tramo de los "
                "64 KB de RAM, la vista de cerca dibujada por la tabla de "
                "nombres y el cursor convertido en sprite (de 3,2 a 43 vueltas "
                "por segundo), el mapa general dibujado en 0,7 segundos en vez "
                "de 3,9, la batalla refrescando sólo lo que cambia, arreglada "
                "la fuerza de la tropa en batalla, rota desde 1988, Gollum "
                "convertido en hobbit, dos héroes más, Tom Bombadil y Radagast, "
                "cada unidad del mapa marcada con el Anillo, y la pantalla de "
                "antes de la batalla a velocidad humana. La web del parche "
                "sigue contando el cartucho tal como estaba el día 10; el "
                "repositorio lo tiene todo.",
         )),
    dict(id="penguinadventure", clave="penguinadventure",
         clase="nuevo", fecha="2026-09-16T12:10:00+02:00",
         titulo=dict(en="Penguin Adventure, taken apart",
                     es="Penguin Adventure, desmontado"),
         resumen=dict(
             en="The 128 KB sequel to Antarctic Adventure, explained byte for "
                "byte and commented to 44.6% with no routine left under the "
                "10% line. Out of it came two hidden keyboard codes, NORIKO "
                "and KAZUMI, which turn on a CONTINUE that does not exist "
                "without them: the nine keys the cartridge watches are exactly "
                "the letters of those two names. Both are verified in the "
                "emulator, not just read off the listing.",
             es="La continuación de Antarctic Adventure, 128 KB explicados byte "
                "a byte y comentados al 44,6 % sin dejar una sola rutina por "
                "debajo del listón del 10 %. De ahí salieron dos claves de "
                "teclado escondidas, NORIKO y KAZUMI, que encienden un "
                "CONTINUE que sin ellas no existe: las nueve teclas que el "
                "cartucho vigila son exactamente las letras de esos dos "
                "nombres. Las dos están comprobadas en el emulador, no sólo "
                "leídas del listado.",
         )),
    dict(id="f1spirit-100", clave="f1spirit",
         clase="actualiza", fecha="2026-09-15T14:21:39+02:00",
         titulo=dict(en="F-1 Spirit, at 100%",
                     es="F-1 Spirit, al 100 %"),
         resumen=dict(
             en="The last 504 bytes of the MegaROM are accounted for, and none of "
                "them was code: two compressed drawings nothing draws, three SCC "
                "waveforms no instrument points to, the bar of the split screen and "
                "the rows of two tables no reader reaches. And the demo's four "
                "recorded games, now with their reader.",
             es="Los últimos 504 bytes del MegaROM ya están explicados, y ninguno "
                "era código: dos dibujos comprimidos que no pinta nadie, tres formas "
                "de onda del SCC a las que no apunta ningún instrumento, la barra de "
                "la pantalla partida y filas de dos tablas a las que no llega su "
                "lector. Y las cuatro partidas grabadas de la demo, ya con quien las "
                "lee.")),
    dict(id="warinmiddleearth-cartucho", clave="warinmiddleearth-patch",
         clase="actualiza", fecha="2026-09-10T18:39:33+02:00",
         titulo=dict(en="War in Middle Earth: the tape, now a cartridge",
                     es="War in Middle Earth: la cinta, ahora en cartucho"),
         resumen=dict(
             en="The game is untouched: a 64 KB ASCII16 cartridge whose loader "
                "leaves RAM exactly as the tape loader leaves it and jumps to the "
                "same place. Checked byte for byte against the tape, RAM, VRAM, VDP "
                "and PSG, on four machines. Nine seconds instead of six and a half "
                "minutes.",
             es="El juego no se toca: un cartucho ASCII16 de 64 KB cuyo cargador "
                "deja la RAM exactamente como la deja el de la cinta y salta al "
                "mismo sitio. Cotejado byte a byte contra la cinta -RAM, VRAM, VDP y "
                "PSG- en cuatro maquinas. Nueve segundos en vez de seis minutos y "
                "medio.")),
    dict(id="holeinonepro", clave="holeinonepro", clase="nuevo",
         fecha="2026-09-09T17:49:39+02:00"),
    dict(id="serie-db", clave="serie-db", clase="nuevo",
         fecha="2026-09-09T08:42:16+02:00"),
    dict(id="twinbee", clave="twinbee", clase="nuevo",
         fecha="2026-09-09T01:33:11+02:00"),
    dict(id="bomberman", clave="bomberman", clase="nuevo",
         fecha="2026-09-08T16:27:46+02:00"),
    dict(id="boxing", clave="boxing", clase="nuevo",
         fecha="2026-09-07T17:53:17+02:00"),
    dict(id="knightmare", clave="knightmare", clase="nuevo",
         fecha="2026-09-07T14:35:38+02:00"),
    dict(id="yiearkungfu2", clave="yiearkungfu2", clase="nuevo",
         fecha="2026-09-07T10:25:53+02:00"),
    dict(id="gamemaster", clave="gamemaster", clase="nuevo",
         fecha="2026-09-06T12:40:39+02:00"),
    dict(id="trailblazer", clave="trailblazer", clase="nuevo",
         fecha="2026-09-06T08:39:47+02:00"),
    dict(id="goonies", clave="goonies", clase="nuevo",
         fecha="2026-09-06T01:10:05+02:00"),
    dict(id="hypersports3", clave="hypersports3", clase="nuevo",
         fecha="2026-09-05T20:49:28+02:00"),
    dict(id="soccer", clave="soccer", clase="nuevo",
         fecha="2026-09-05T13:18:27+02:00"),
    dict(id="pingpong", clave="pingpong", clase="nuevo",
         fecha="2026-09-05T09:45:46+02:00"),
    dict(id="roadfighter", clave="roadfighter", clase="nuevo",
         fecha="2026-09-04T22:52:44+02:00"),
    dict(id="descubrimiento", clave="descubrimiento", clase="nuevo",
         fecha="2026-09-04T18:30:22+02:00"),
    dict(id="mopiranger", clave="mopiranger", clase="nuevo",
         fecha="2026-09-04T17:24:27+02:00"),
    dict(id="yiearkungfu", clave="yiearkungfu", clase="nuevo",
         fecha="2026-09-04T11:44:23+02:00"),
    dict(id="baseball", clave="baseball", clase="nuevo",
         fecha="2026-09-04T08:09:43+02:00"),
    dict(id="kingsvalley", clave="kingsvalley", clase="nuevo",
         fecha="2026-09-04T06:42:22+02:00"),
    dict(id="warinmiddleearth-patch", clave="warinmiddleearth-patch", clase="nuevo",
         fecha="2026-09-03T14:48:48+02:00"),
    dict(id="3dgolf", clave="3dgolf", clase="nuevo",
         fecha="2026-09-03T12:05:35+02:00"),
    dict(id="casioworldopen", clave="casioworldopen", clase="nuevo",
         fecha="2026-09-03T10:49:34+02:00"),
    dict(id="holeinone", clave="holeinone", clase="nuevo",
         fecha="2026-09-03T08:21:14+02:00"),
    dict(id="tennis", clave="tennis", clase="nuevo",
         fecha="2026-09-02T13:32:50+02:00"),
    dict(id="golf", clave="golf", clase="nuevo",
         fecha="2026-09-02T09:06:14+02:00"),
    dict(id="skyjaguar", clave="skyjaguar", clase="nuevo",
         fecha="2026-09-01T21:18:08+02:00"),
    dict(id="nemesis", clave="nemesis", clase="nuevo",
         fecha="2026-08-30T16:57:19+02:00"),
    dict(id="hypersports2", clave="hypersports2", clase="nuevo",
         fecha="2026-08-30T13:17:34+02:00"),
    dict(id="cabbagepatch", clave="cabbagepatch", clase="nuevo",
         fecha="2026-08-30T10:20:19+02:00"),
    dict(id="hypersports1", clave="hypersports1", clase="nuevo",
         fecha="2026-08-30T02:16:25+02:00"),
    dict(id="hyperrally", clave="hyperrally", clase="nuevo",
         fecha="2026-08-30T01:42:22+02:00"),
    dict(id="war", clave="war", clase="nuevo",
         fecha="2026-08-29T19:05:04+02:00"),
    dict(id="demonia", clave="demonia", clase="nuevo",
         fecha="2026-08-29T18:31:14+02:00"),
    dict(id="hyperolympic2", clave="hyperolympic2", clase="nuevo",
         fecha="2026-08-29T15:02:35+02:00"),
    dict(id="hyperolympic1", clave="hyperolympic1", clase="nuevo",
         fecha="2026-08-29T15:02:12+02:00"),
    dict(id="mahjong-en", clave="mahjong-en", clase="nuevo",
         fecha="2026-08-29T12:08:09+02:00"),
    dict(id="billiards", clave="billiards", clase="nuevo",
         fecha="2026-08-29T01:44:05+02:00"),
    dict(id="mahjong", clave="mahjong", clase="nuevo",
         fecha="2026-08-28T23:51:06+02:00"),
    dict(id="supercobra", clave="supercobra", clase="nuevo",
         fecha="2026-08-22T10:58:55+02:00"),
    dict(id="frogger", clave="frogger", clase="nuevo",
         fecha="2026-08-20T12:14:37+02:00"),
    dict(id="timepilot", clave="timepilot", clase="nuevo",
         fecha="2026-08-20T10:56:00+02:00"),
    dict(id="pippols", clave="pippols", clase="nuevo",
         fecha="2026-08-20T09:58:06+02:00"),
    dict(id="f1spirit", clave="f1spirit", clase="nuevo",
         fecha="2026-08-19T19:45:54+02:00"),
    dict(id="monkey", clave="monkey", clase="nuevo",
         fecha="2026-08-19T01:27:36+02:00"),
    dict(id="athletic", clave="athletic", clase="nuevo",
         fecha="2026-08-18T23:31:07+02:00"),
    dict(id="pitfall", clave="pitfall", clase="nuevo",
         fecha="2026-08-17T16:18:15+02:00"),
    dict(id="antarctic", clave="antarctic", clase="nuevo",
         fecha="2026-08-13T15:42:25+02:00"),
    dict(id="stardust", clave="stardust", clase="nuevo",
         fecha="2026-08-06T09:14:07+02:00"),
    dict(id="colt36", clave="colt36", clase="nuevo",
         fecha="2026-08-05T14:08:25+02:00"),
    dict(id="alehop", clave="alehop", clase="nuevo",
         fecha="2026-08-04T16:16:54+02:00"),
    dict(id="temptations", clave="temptations", clase="nuevo",
         fecha="2026-08-04T09:21:22+02:00"),
]

CATEGORIAS = [
    dict(
        id="disassemblies",
        titulo=dict(en="The disassemblies", es="Los desensamblados"),
        menu=dict(en="Disassemblies", es="Desensamblados"),
        intro=dict(
            en=f"{N_JUEGOS} games for the MSX, {N_CINTAS} off cassette tapes, "
               f"{N_CARTUCHOS} off cartridges and {N_DISCOS} off disks, taken apart byte by byte and "
               f"commented. {N_TERMINADOS} of them are finished: every byte "
               f"accounted for, and the source giving the original back byte for "
               f"byte. The ones still in progress say so.",
            es=f"{N_JUEGOS} juegos de MSX, {N_CINTAS} de cinta de cassette, "
               f"{N_CARTUCHOS} de cartucho y {N_DISCOS} de disquete, desmontados byte a byte y comentados. "
               f"{N_TERMINADOS} están terminados: cada byte explicado y el código "
               f"fuente devolviendo el original byte a byte. Los que siguen en "
               f"marcha lo dicen.",
        ),
        proyectos=DESENSAMBLADOS + HERRAMIENTAS,
        partes=[
            dict(id="numbers",
                 titulo=dict(en="The series in numbers", es="La serie en cifras"),
                 html=html_cifras),
            *[dict(id=g["id"], titulo=g["titulo"], proyectos=del_grupo(g["id"]))
              for g in GRUPOS],
            dict(id="method",
                 titulo=dict(en="How they are made", es="Cómo están hechos"),
                 html=html_metodo),
            # Antes era una seccion propia; con los botones de arriba va aqui.
            # Su id sigue siendo "tools": los enlaces viejos a #tools valen.
            dict(id="tools",
                 titulo=dict(en="The series from the inside", es="La serie por dentro"),
                 intro=dict(
                    en="Not a game: the measurements. What the disassemblies look like "
                       "when you put all of them side by side and measure again instead "
                       "of trusting what each one says about itself &mdash; which is how "
                       "you find out that the same routine goes by twelve names, and "
                       "that four published figures had quietly gone stale.",
                    es="Esto no es un juego: son las medidas. Lo que se ve en los "
                       "desensamblados cuando se ponen todos uno al lado del otro y se "
                       "vuelve a medir en vez de fiarse de lo que cada uno dice de sí "
                       "mismo &mdash;que es como se descubre que la misma rutina lleva "
                       "doce nombres, y que cuatro cifras publicadas se habían quedado "
                       "viejas sin que nadie se enterara&mdash;.",
                 ),
                 proyectos=HERRAMIENTAS),
        ],
    ),
    dict(
        id="patches",
        titulo=dict(en="The patches", es="Los parches"),
        menu=dict(en="Patches", es="Parches"),
        intro=dict(
            en="What comes after understanding a cartridge: changing it. Same "
               "rule as the disassemblies &mdash; the build has to prove that "
               "outside the blocks it declares, the ROM is identical to the "
               "original. What is distributed is the difference file, never a "
               "cartridge image.",
            es="Lo que viene después de entender un cartucho: cambiarlo. Con la "
               "misma regla que los desensamblados &mdash;la construcción tiene "
               "que demostrar que, fuera de los bloques que declara, la ROM es "
               "idéntica a la original&mdash;. Lo que se distribuye es el fichero "
               "de diferencias, nunca una imagen de cartucho.",
        ),
        proyectos=PARCHES,
    ),
    dict(
        id="utilities",
        titulo=dict(en="The utilities", es="Las utilidades"),
        menu=dict(en="Utilities", es="Utilidades"),
        intro=dict(
            en="Tools that came out of doing things with the MSX: for the "
               "Yamanooto cartridge, for networking, for editing graphics and "
               "files, and a couple from outside the MSX. Each one links to its "
               "repository, with the code and the instructions.",
            es="Herramientas que salieron de hacer cosas con el MSX: para el "
               "cartucho Yamanooto, para la red, para editar gráficos y ficheros, "
               "y alguna fuera del MSX. Cada una enlaza a su repositorio, con el "
               "código y las instrucciones.",
        ),
        proyectos=UTILIDADES,
    ),
    dict(
        id="games",
        titulo=dict(en="The games", es="Los juegos"),
        menu=dict(en="Games", es="Juegos"),
        intro=dict(
            en="Games made from scratch, not taken apart: for the MSX, for the "
               "Game Gear, for a BBS and for the PC.",
            es="Juegos hechos desde cero, no desmontados: para MSX, para Game "
               "Gear, para una BBS y para PC.",
        ),
        proyectos=JUEGOS,
    ),
    dict(
        id="msxon",
        titulo=dict(en="MSXon", es="MSXon"),
        menu=dict(en="MSXon", es="MSXon"),
        intro=dict(
            en="An online gaming platform for real MSX2 computers: a server on "
               "the internet, a lobby on the MSX and the games, all over TCP/IP.",
            es="Una plataforma de juegos online para MSX2 reales: un servidor en "
               "internet, un lobby en el MSX y los juegos, todo sobre TCP/IP.",
        ),
        proyectos=MSXON,
    ),
    # Para anadir otra categoria: una lista de proyectos con estos mismos campos
    # y otra entrada aqui, con 'partes' si las necesita. El menu y las secciones
    # salen de esta lista.
]

TXT = dict(
    en=dict(
        titulo="antxiko &mdash; commented disassemblies of 8-bit games",
        claim="Old 8-bit binaries taken apart byte by byte and commented, with the "
              "tools to rebuild them: nothing gets claimed that the binary does not "
              "show, and the source has to give the original back, byte for byte. "
              f"Right now that means {N_JUEGOS} MSX games.",
        ficha=[f"<b>{N_JUEGOS}</b> games", f"<b>{ANIOS}</b>",
               "MSX",
               f"<b>{N_CINTAS}</b> tapes &middot; <b>{N_CARTUCHOS}</b> cartridges &middot; <b>{N_DISCOS}</b> disks"],
        menu_gh="GitHub",
        menu_feed="Feed",
        entrar="Open the section",
        feed_nuevo=dict(disassemblies="{}: disassembled", patches="{}: published",
                        tools="{}: published", utilities="{}: published",
                        games="{}: published", msxon="{}: published"),
        feed_actualiza="{}: updated",
        otro=("es/", "En castellano"),
        cifras=[(str(N_JUEGOS), "games taken apart"),
                (str(N_TERMINADOS), "finished at 100%"),
                (str(N_CON_WEB), "with a website"),
                (str(N_CINTAS), "cassette tapes"),
                (str(N_CARTUCHOS), "cartridges"),
                (str(N_DISCOS), "games on disk"),
                ("3", "builds of Antarctic Adventure")],
        met=["Every project follows the same rule: nothing gets claimed that the "
             "binary does not show. <code>make</code> extracts the game from the "
             "tape or the cartridge, traces the code from its real entry points, "
             "generates the commented listings, then reassembles them and demands "
             "the original back, byte for byte.",
             "That test settles whether a listing can be trusted, but not whether "
             "it is right: if graphics are read as instructions, the bytes still "
             "come out identical and only the listing lies. So each project carries "
             "a second, different check &mdash; a budget where every byte has to be "
             "either code the tracer genuinely reaches, or a data range with a name "
             "and an explanation &mdash; plus tests that check what the "
             "documentation says against the binary.",
             "The comments live apart from the listings, anchored to the address "
             "they describe, so they survive a re-analysis of the binary. And much "
             "of what is claimed was not deduced by reading but measured with the "
             "openMSX emulator: watchpoints on memory to see which code touches "
             "each variable, and sampling the program counter during play to know "
             "what actually executes.",
             "No tape or cartridge image is distributed in any of these "
             "repositories. To rebuild a project you need your own copy of the "
             "game; each repository states the sha256 it expects."],
        e_repo="Repository", e_web="Website",
        pie="Documentation and preservation work on 8-bit software. Each game's "
            "code, graphics and sound belong to its authors and rights holders; "
            "what is published here is the analysis, the comments and the tools. "
            "No tape or cartridge image is distributed.",
    ),
    es=dict(
        titulo="antxiko &mdash; desensamblados comentados de juegos de 8 bits",
        claim="Binarios viejos de 8 bits desmontados byte a byte y comentados, con "
              "las herramientas para volver a montarlos: no se afirma nada que el "
              "binario no enseñe, y el código fuente tiene que devolver el "
              f"original, byte a byte. Ahora mismo son {N_JUEGOS} juegos de MSX.",
        ficha=[f"<b>{N_JUEGOS}</b> juegos", f"<b>{ANIOS}</b>",
               "MSX",
               f"<b>{N_CINTAS}</b> cintas &middot; <b>{N_CARTUCHOS}</b> cartuchos &middot; <b>{N_DISCOS}</b> disquetes"],
        menu_gh="GitHub",
        menu_feed="Novedades",
        entrar="Entrar en la sección",
        feed_nuevo=dict(disassemblies="{}: desensamblado", patches="{}: publicado",
                        tools="{}: publicada", utilities="{}: publicada",
                        games="{}: publicado", msxon="{}: publicado"),
        feed_actualiza="{}: novedades",
        otro=("../", "In English"),
        cifras=[(str(N_JUEGOS), "juegos desmontados"),
                (str(N_TERMINADOS), "terminados al 100 %"),
                (str(N_CON_WEB), "con web publicada"),
                (str(N_CINTAS), "cintas de cassette"),
                (str(N_CARTUCHOS), "cartuchos"),
                (str(N_DISCOS), "juegos en disquete"),
                ("3", "compilaciones de Antarctic Adventure")],
        met=["Todos los proyectos siguen la misma regla: no se afirma nada que el "
             "binario no enseñe. <code>make</code> extrae el juego de la cinta o "
             "del cartucho, traza el código desde sus puntos de entrada de verdad, "
             "genera los listados comentados y luego los reensambla y exige que "
             "vuelva a salir el original, byte a byte.",
             "Esa prueba decide si un listado es de fiar, pero no si es correcto: "
             "si unos gráficos se leen como instrucciones, los bytes salen "
             "idénticos igual y lo único que miente es el listado. Por eso cada "
             "proyecto lleva una segunda comprobación, distinta &mdash;un "
             "presupuesto en el que cada byte tiene que ser o código al que el "
             "trazador llega de verdad, o un rango de datos con nombre y "
             "explicación&mdash;, más unos tests que cotejan contra el binario lo "
             "que dice la documentación.",
             "Los comentarios viven aparte de los listados, anclados a la dirección "
             "que describen, así que sobreviven a un reanálisis del binario. Y "
             "buena parte de lo que se afirma no se dedujo leyendo, sino midiendo "
             "con el emulador openMSX: watchpoints en memoria para ver qué código "
             "toca cada variable, y muestreo del contador de programa mientras se "
             "juega para saber qué se ejecuta de verdad.",
             "En ninguno de estos repositorios se distribuye la cinta ni la imagen "
             "del cartucho. Para reconstruir un proyecto hace falta una copia "
             "propia del juego; cada repositorio dice el sha256 que espera."],
        e_repo="Repositorio", e_web="Web",
        pie="Trabajo de documentación y preservación sobre software de 8 bits. El "
            "código, los gráficos y el sonido de cada juego siguen siendo de sus "
            "autores y titulares de derechos; lo que se publica aquí es el "
            "análisis, los comentarios y las herramientas. No se distribuye "
            "ninguna cinta ni imagen de cartucho.",
    ),
)


def tarjeta(p, idioma, t):
    enlaces = []
    if p["repo"]:
        enlaces.append(f'<a href="{p["repo"]}">{t["e_repo"]}</a>')
    if p["web"]:
        enlaces.append(f'<a href="{p["web"]}">{t["e_web"]}</a>')
    nota = p["nota"][idioma]
    if nota:
        enlaces.append(f"<em>{nota}</em>")
    return ('<article class="proy">'
            f'<h3>{p["titulo"]} <span>{p["anio"]}</span></h3>'
            f'<p class="meta">{p["meta"][idioma]}</p>'
            f'<p class="claim">{p["claim"][idioma]}</p>'
            f'<p class="datos">{p["datos"][idioma](idioma)}</p>'
            f'<p class="enlaces">{"".join(enlaces)}</p>'
            '</article>')


def rejilla(proyectos, idioma, t):
    return ('<div class="proyectos">'
            + "".join(tarjeta(p, idioma, t) for p in proyectos) + '</div>')


def seccion(c, idioma, t):
    """Una seccion de primer nivel: rotulo, intro y, o bien la rejilla de sus
    proyectos, o bien sus partes con un menu propio para saltar entre ellas."""
    partes = c.get("partes")
    if not partes:
        cuerpo = f'  {rejilla(c["proyectos"], idioma, t)}\n'
    else:
        cuerpo = ('  <nav class="docs">'
                  + "".join(f'<a href="#{p["id"]}">{p["titulo"][idioma]}</a>'
                            for p in partes)
                  + '</nav>\n')
        for p in partes:
            if "proyectos" in p:
                rotulo = (f'{p["titulo"][idioma]} '
                          f'<span>{cuenta(p["proyectos"], idioma)}</span>')
                dentro = rejilla(p["proyectos"], idioma, t)
                if "intro" in p:
                    dentro = (f'<p class="n" style="margin-bottom:1.5rem;'
                              f'color:var(--suave)">{p["intro"][idioma]}</p>\n'
                              f'    {dentro}')
            else:
                rotulo = p["titulo"][idioma]
                dentro = p["html"](idioma, t)
            cuerpo += (f'  <div class="parte" id="{p["id"]}">\n'
                       f'    <h3>{rotulo}</h3>\n'
                       f'    {dentro}\n'
                       f'  </div>\n')
    return (f'\n<section id="{c["id"]}">\n'
            f'  <h2>{c["titulo"][idioma]}</h2>\n'
            f'  <p class="n" style="margin-bottom:2rem;color:var(--suave)">'
            f'{c["intro"][idioma]}</p>\n'
            f'{cuerpo}'
            f'</section>\n')


def visibles():
    """Las secciones que salen: una sin proyectos no sale ni en el menu."""
    return [c for c in CATEGORIAS if c["proyectos"]]


def comprueba():
    """Que al repartir una seccion en partes no se pierda ni se repita nada."""
    ids = [g["id"] for g in GRUPOS]
    for p in DESENSAMBLADOS:
        if p.get("grupo") not in ids:
            raise SystemExit(f"{p['clave']}: grupo {p.get('grupo')!r} no esta en GRUPOS")
    for c in CATEGORIAS:
        for parte in c.get("partes", []):
            if "proyectos" in parte and not parte["proyectos"]:
                raise SystemExit(f"{c['id']}/{parte['id']}: parte sin proyectos")
        if c.get("partes"):
            repartidos = sorted(p["clave"] for parte in c["partes"]
                                for p in parte.get("proyectos", []))
            if repartidos != sorted(p["clave"] for p in c["proyectos"]):
                raise SystemExit(f"{c['id']}: las partes no reparten exactamente "
                                 f"sus proyectos")
    # las novedades: lo que rompe un feed sin que se note hasta que un lector
    # lo rechaza o ensena todo como nuevo
    claves = {p["clave"] for p in todos()}
    ids = [n["id"] for n in NOVEDADES]
    if len(ids) != len(set(ids)):
        raise SystemExit("NOVEDADES: hay un id repetido")
    anterior = None
    for n in NOVEDADES:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", n["id"]):
            raise SystemExit(f"NOVEDADES: id {n['id']!r} con caracteres que no van en un tag:")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}", n["fecha"]):
            raise SystemExit(f"NOVEDADES {n['id']}: la fecha {n['fecha']!r} no es RFC 3339 con huso")
        fecha = datetime.fromisoformat(n["fecha"])
        if anterior is not None and fecha > anterior:
            raise SystemExit(f"NOVEDADES: {n['id']} esta mas abajo que una mas vieja")
        anterior = fecha
        if n["clave"] not in claves:
            raise SystemExit(f"NOVEDADES {n['id']}: la clave {n['clave']!r} no es de ningun proyecto")
        for otra in n.get("otras", ()):
            if otra not in claves:
                raise SystemExit(f"NOVEDADES {n['id']}: la clave {otra!r} no es de ningun proyecto")
        if n["clase"] not in ("nuevo", "actualiza"):
            raise SystemExit(f"NOVEDADES {n['id']}: clase {n['clase']!r}")
        for campo in ("titulo", "resumen"):
            if campo in n and set(n[campo]) != {"en", "es"}:
                raise SystemExit(f"NOVEDADES {n['id']}: {campo} tiene que ir en 'en' y 'es'")
    sin = claves - {c for n in NOVEDADES for c in (n["clave"], *n.get("otras", ()))}
    if sin:
        raise SystemExit(f"proyectos sin novedad en NOVEDADES: {sorted(sin)}")


# ------------------------------------------------------------------ el feed
FEED = dict(en=dict(ruta="feed.xml", pagina=""),
            es=dict(ruta="es/feed.xml", pagina="es/"))


def todos():
    """Todos los proyectos de la portada, de todas las secciones."""
    return [p for c in CATEGORIAS for p in c["proyectos"]]


def proyecto(clave):
    for p in todos():
        if p["clave"] == clave:
            return p
    raise KeyError(clave)


def categoria_de(clave):
    # La serie por dentro va ahora dentro de los desensamblados, pero su
    # noticia tiene que seguir diciendo "publicada": el feed no cambia.
    if any(p["clave"] == clave for p in HERRAMIENTAS):
        return "tools"
    for c in CATEGORIAS:
        if any(p["clave"] == clave for p in c["proyectos"]):
            return c["id"]
    raise KeyError(clave)


def texto_plano(s):
    """De un texto de la portada a texto para el XML: fuera las etiquetas, las
    entidades HTML resueltas a sus letras (&middot; -> el punto de verdad) y
    despues escapado lo que XML exige. Es el UNICO camino de un texto al feed."""
    return saxutils.escape(html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def titulo_de(n, idioma):
    if "titulo" in n:
        return n["titulo"][idioma]
    p, t = proyecto(n["clave"]), TXT[idioma]
    if n["clase"] == "nuevo":
        return t["feed_nuevo"][categoria_de(n["clave"])].format(p["titulo"])
    return t["feed_actualiza"].format(p["titulo"])


def resumen_de(n, idioma):
    if "resumen" in n:
        return n["resumen"][idioma]
    p = proyecto(n["clave"])
    return "%s. %s." % (p["meta"][idioma], p["datos"][idioma](idioma))


def enlace_de(n):
    if "enlace" in n:
        return n["enlace"]
    p = proyecto(n["clave"])
    return p["web"] or p["repo"]


def feed(idioma):
    """Atom 1.0 (RFC 4287). Un feed por idioma, enlazados entre si; el 'updated'
    del feed es la fecha de la novedad mas nueva, no la hora del build, para
    que regenerar sin novedades no cambie ni un byte."""
    t = TXT[idioma]
    otro = "es" if idioma == "en" else "en"
    lineas = [
        '<?xml version="1.0" encoding="utf-8"?>',
        f'<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="{idioma}">',
        f'  <title>{texto_plano(t["titulo"])}</title>',
        f'  <subtitle>{texto_plano(t["claim"])}</subtitle>',
        f'  <id>tag:{DOMINIO},2026:feed/{idioma}</id>',
        f'  <link rel="self" type="application/atom+xml" href="{SITIO}/{FEED[idioma]["ruta"]}"/>',
        f'  <link rel="alternate" type="text/html" hreflang="{idioma}" href="{SITIO}/{FEED[idioma]["pagina"]}"/>',
        f'  <link rel="alternate" type="application/atom+xml" hreflang="{otro}" href="{SITIO}/{FEED[otro]["ruta"]}"/>',
        f'  <updated>{NOVEDADES[0]["fecha"]}</updated>',
        f'  <author><name>{USUARIO}</name><uri>https://github.com/{USUARIO}</uri></author>',
    ]
    for n in NOVEDADES[:LIMITE]:
        lineas += [
            '  <entry>',
            f'    <id>tag:{DOMINIO},2026:novedad/{idioma}/{n["id"]}</id>',
            f'    <title>{texto_plano(titulo_de(n, idioma))}</title>',
            f'    <link rel="alternate" type="text/html" href="{saxutils.escape(enlace_de(n))}"/>',
            f'    <published>{n["fecha"]}</published>',
            f'    <updated>{n["fecha"]}</updated>',
            f'    <summary type="text">{texto_plano(resumen_de(n, idioma))}</summary>',
            '  </entry>',
        ]
    lineas.append('</feed>')
    return "\n".join(lineas) + "\n"


# Los enlaces viejos a una seccion o a una parte de la portada (/#patches,
# /#konami...) llevan ahora a su pagina. Sale de las listas: {ancla: ruta}.
def anclas_viejas():
    m = {}
    for c in visibles():
        m[c["id"]] = c["id"] + "/"
        for parte in c.get("partes", []):
            m[parte["id"]] = c["id"] + "/#" + parte["id"]
    return m


REDIRIGE = """
(function(){
  var m = %s;
  var h = decodeURIComponent(location.hash.slice(1));
  if (h && m.hasOwnProperty(h)) location.replace(m[h]);
})();
"""


def resumen(c, idioma, t):
    """En la portada, cada seccion es su rotulo, su intro y la puerta a su
    pagina. El id es el de la seccion: un /#patches sin JavaScript cae aqui."""
    return (f'\n<div class="resumen" id="{c["id"]}">\n'
            f'  <h2>{c["titulo"][idioma]}</h2>\n'
            f'  <p class="n" style="margin-bottom:1.2rem;color:var(--suave)">'
            f'{c["intro"][idioma]}</p>\n'
            f'  <p><a class="entrar" href="{c["id"]}/">{t["entrar"]} &rarr;</a></p>\n'
            f'</div>\n')


def pagina(idioma, c=None):
    """La portada (c=None) o la pagina de la seccion c. Las de seccion viven en
    <id>/ (ingles) y es/<id>/ (castellano): un nivel mas abajo que su portada."""
    t = TXT[idioma]
    otro = "es" if idioma == "en" else "en"
    raiz = "../" if c else ""
    sub = c["id"] + "/" if c else ""
    # lo que lleva al otro idioma: de / a es/ y de es/ a / (y lo mismo con <id>/)
    al_otro = ("es/" if idioma == "en" else "../") if not c else \
              ("../es/" + sub if idioma == "en" else "../../" + sub)
    otro_feed = ("es/feed.xml" if idioma == "en" else "../feed.xml") if not c else \
                ("../es/feed.xml" if idioma == "en" else "../../feed.xml")

    nav = ""
    for x in visibles():
        actual = ' aria-current="page"' if c is x else ""
        nav += f'<a class="sec" href="{raiz}{x["id"]}/"{actual}>{x["menu"][idioma]}</a>'
    nav += f'<a href="{raiz}feed.xml">{t["menu_feed"]}</a>'
    nav += f'<a href="https://github.com/{USUARIO}">{t["menu_gh"]}</a>'
    nav += (f'<a href="{al_otro}" style="margin-left:auto;color:var(--oro)">'
            f'{t["otro"][1]}</a>')

    ficha = "".join(f"<span>{x}</span>" for x in t["ficha"])
    if c:
        titulo = f'{c["titulo"][idioma]} &mdash; antxiko'
        cuerpo = seccion(c, idioma, t)
        script = ""
    else:
        titulo = t["titulo"]
        cuerpo = "".join(resumen(x, idioma, t) for x in visibles())
        script = "<script>" + REDIRIGE % json.dumps(anclas_viejas()) + "</script>\n"
    # El feed de este idioma y el del otro, para que el navegador o el lector lo
    # encuentren solos. Aunque la pagina no lleva <head>, el parser HTML5 mete
    # estos <link> en el head implicito: tienen que ir ANTES del primer <div>.
    return f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{titulo}</title>
<link rel="alternate" type="application/atom+xml" hreflang="{idioma}" title="{t['menu_feed']}" href="{raiz}feed.xml">
<link rel="alternate" type="application/atom+xml" hreflang="{otro}" title="{TXT[otro]['menu_feed']}" href="{otro_feed}">
<style>{ESTILO}{EXTRA}</style>

<div class="w">
<header class="top">
  <h1><a href="{raiz or './'}" style="color:inherit;text-decoration:none">antxiko<span>/</span></a></h1>
  <p class="claim">{t['claim']}</p>
  <div class="ficha">{ficha}</div>
</header>
<nav>{nav}</nav>
{cuerpo}
<footer>{t['pie']}</footer>
</div>
{script}"""


def paginas():
    """(ruta, idioma, html) de todo lo que se escribe: dos portadas y, por cada
    seccion visible, su pagina en los dos idiomas."""
    for idioma, base in (("en", ""), ("es", "es/")):
        yield base + "index.html", idioma, pagina(idioma)
        for c in visibles():
            yield base + c["id"] + "/index.html", idioma, pagina(idioma, c)


def main():
    comprueba()
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for ruta, idioma, texto in paginas():
        destino = os.path.join(raiz, ruta)
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        with open(destino, "w", encoding="utf-8", newline="\n") as f:
            f.write(texto)
        print("  %s: %d KB (%s)" % (ruta, len(texto) // 1024, idioma))
    for idioma, f in FEED.items():
        destino = os.path.join(raiz, f["ruta"])
        xml = feed(idioma)
        with open(destino, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(xml)
        print("  %s: %d KB, %d entradas (%s)"
              % (f["ruta"], len(xml) // 1024, min(LIMITE, len(NOVEDADES)), idioma))
    return 0


if __name__ == "__main__":
    sys.exit(main())
