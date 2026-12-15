"""Scalable VortexMedia artwork for the player and Explorer."""


def svg(width, height, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">{body}</svg>'


def vortex(outer, middle, inner):
    # Three concentric 270-degree arcs on a 248-unit grid.
    return f"""
    <g fill="none" stroke-width="17.7" stroke-linecap="round">
      <path stroke="{outer}" d="M124 9 A115 115 0 1 1 9 124"/>
      <path stroke="{middle}" d="M166 51.25 A84 84 0 1 0 196.75 166"/>
      <path stroke="{inner}" d="M78.1 150.5 A53 53 0 1 1 150.5 169.9"/>
    </g>
    <path fill="{inner}" d="M104 97 Q104 90.5 110.2 93.5 L157 120.4
      Q162 124 157 127.6 L110.2 154.5 Q104 157.5 104 151Z"/>"""


GRADIENT = """
<defs>
  <linearGradient id="brand" x1="0" y1="0" x2="1" y2="1">
    <stop stop-color="#682cdd"/><stop offset=".52" stop-color="#3a5ec3"/>
    <stop offset="1" stop-color="#098eb0"/>
  </linearGradient>
</defs>"""

APP_ICON = svg(256, 256, GRADIENT + """
<rect width="256" height="256" rx="62" fill="url(#brand)"/>
<g transform="translate(52 52) scale(.613)">""" +
               vortex("white", "white", "white") + "</g>")

VIDEO_ICON = svg(256, 256, GRADIENT + """
<path fill="url(#brand)" d="M53 4H155L233 82V226Q233 252 207 252H53
                            Q27 252 27 226V30Q27 4 53 4Z"/>
<path fill="#d9dcff" d="M155 4V60Q155 82 177 82H233Z"/>
<g transform="translate(48 74) scale(.66)">""" +
                 vortex("white", "white", "white") + "</g>")

# Outlined lettering keeps the two weights and spacing independent of system fonts.
WORDMARK = svg(1095, 248, """
<defs>
  <linearGradient id="outer" x1="0" y1="0" x2="1" y2="1">
    <stop stop-color="#8067fa"/><stop offset="1" stop-color="#26ccec"/>
  </linearGradient>
  <linearGradient id="middle" x1="1" y1="1" x2="0" y2="0">
    <stop stop-color="#7372f9"/><stop offset="1" stop-color="#32c3ef"/>
  </linearGradient>
  <linearGradient id="inner" x1="0" y1="1" x2="1" y2="0">
    <stop stop-color="#697ef9"/><stop offset="1" stop-color="#37b6ef"/>
  </linearGradient>
</defs>""" + vortex("url(#outer)", "url(#middle)", "url(#inner)") + """
<g fill="white" fill-rule="evenodd" transform="translate(-455 -220)">
  <path d="M761 294H780L799 379H803L822 294H841L817 391H785Z"/>
  <path d="M877 320C855 320 841 335 841 356.5S855 393 877 393
           S913 378 913 356.5S899 320 877 320Z
           M877 336C889 336 895 344 895 356.5S889 377 877 377
           S859 369 859 356.5S865 336 877 336Z"/>
  <path d="M924 322H941V330H944Q947 322 958 322H965V338H956
           Q942 338 942 352V391H924Z"/>
  <path d="M986 301H1003V322H1021V337H1003V372Q1003 376 1008 376
           H1020V391H1001Q986 391 986 376V337H969V322H986Z"/>
  <path d="M1095 362H1045Q1047 378 1063 378Q1074 378 1079 368L1093 375
           Q1084 393 1063 393C1041 393 1027 378 1027 356.5
           S1041 320 1062 320C1082 320 1095 335 1095 356Z
           M1045 348H1077Q1075 335 1062 335Q1049 335 1045 348Z"/>
  <path d="M1096 322H1117L1131 345H1134L1149 322H1169L1145 356L1170 391
           H1149L1134 368H1131L1116 391H1096L1120 356Z"/>
</g>
<g fill="#a7b1ff" fill-rule="evenodd" transform="translate(-455 -220)">
  <path d="M1180 391V294H1202L1227 383H1230L1255 294H1277V391H1266V302H1263
           L1238 391H1219L1194 302H1191V391Z"/>
  <path d="M1358 360H1303Q1305 383 1327 383Q1341 383 1347 369L1356 374
           Q1347 393 1326 393C1304 393 1292 378 1292 357S1305 321 1326 321
           Q1358 321 1358 355Z M1303 351H1347Q1345 331 1326 331Q1307 331 1303 351Z"/>
  <path d="M1427 294H1438V391H1427V380H1425Q1418 393 1401 393
           C1381 393 1369 377 1369 357S1381 321 1401 321Q1418 321 1425 334H1427Z
           M1404 331C1389 331 1380 342 1380 357S1389 383 1404 383
           S1427 372 1427 357S1419 331 1404 331Z"/>
  <circle cx="1462" cy="305" r="8.5"/>
  <path d="M1456.5 323H1467.5V391H1456.5Z"/>
  <path d="M1484 342Q1490 321 1513 321Q1540 321 1540 347V377Q1540 382 1545 382
           H1550V391H1541Q1530 391 1530 381H1528Q1521 393 1505 393Q1481 393 1481 372
           Q1481 351 1508 351H1529V346Q1529 331 1513 331Q1498 331 1494 345Z
           M1529 360H1509Q1492 360 1492 372Q1492 383 1507 383Q1529 383 1529 360Z"/>
</g>""")
