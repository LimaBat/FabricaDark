#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==================================================================
  FÁBRICA DARK 3.2 — o mapa do desenho (vídeos animados)

  O mapa no mesmo estilo dos bonecos (contorno grosso escuro, cores chapadas, sombra embaixo), com as coisas
  que a fala conta desenhadas EM CIMA do mapa, cada uma aparecendo na hora em que é dita:

    > mapa: Brasil | calor em Cuiabá | "45 °C" em Cuiabá
    > mapa: mundo | meteoro cai em Yucatán | onda de Yucatán -> Brasil | círculo de 500 km em Yucatán
    > mapa: Japão | avião de Tóquio -> São Paulo
    > mapa: Antártida | gelo derrete em Antártida | mar sobe em Holanda

  A 1ª parte é onde a câmera vai (um país, estado, cidade, oceano, continente ou "mundo"). Cada parte
  depois de "|" é uma coisa no mapa:
    coisa (o que faz) em LUGAR          um desenho no lugar (os mesmos das cenas: meteoro, vulcão, pessoas...)
    coisa de LUGAR -> LUGAR             o caminho de um lugar ao outro, com a coisa viajando (avião, navio, onda...)
    destaque LUGAR                      o país (ou estado) pintado, piscando
    coisa cobre LUGAR                   o lugar vai sendo coberto (gelo, água, fogo, areia...)
    círculo de 500 km em LUGAR          a área em volta do lugar, no tamanho de verdade
    "texto" em LUGAR                    uma etiqueta (bom para números)
  Lugares longe um do outro (ou "mundo", os polos) viram um GLOBO que gira até cada lugar quando ele é citado;
  os outros, o mapa plano com zoom até o lugar.
  Os mapas (Natural Earth e IBGE) e os lugares (OpenStreetMap) são os mesmos do mapa dos vídeos antigos.
==================================================================
"""
from __future__ import annotations

import math
import random
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator, Sequence

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import fabrica_anim as FA
import fabrica_texto as FTX  # noqa: F401  (3.3: texto seguro e centralizado no Pillow)

W, H = 1080, 1920
TINTA = (36, 22, 44)
OCEANO_1, OCEANO_2 = (118, 196, 255), (70, 150, 236)
MAR_PLANO = (96, 176, 246)
AMARELO = (255, 214, 72)
VIEW = (40, 190, 1040, 1250)          # onde o mapa plano enquadra os lugares (a legenda fica embaixo)
GLOBO_C, GLOBO_R = (540, 760), 440    # o globo: centro e raio na tela


def _sa(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", s or "") if unicodedata.category(ch) != "Mn").lower()


def _lim(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return a if x < a else b if x > b else x


def _ease(x: float) -> float:
    x = _lim(x)
    return 1 - (1 - x) ** 3


def _ease_io(x: float) -> float:
    x = _lim(x)
    return 4 * x * x * x if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def _back(x: float, s: float = 1.7) -> float:
    x = _lim(x) - 1
    return x * x * ((s + 1) * x + s) + 1


def _mix(a: tuple, b: tuple, k: float) -> tuple:
    k = _lim(k)
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


# ====================================================================== os lugares conhecidos
# tipo;lat;lon;país no mapa (Natural Earth);extra (abertura em graus, caixa lon0,lon1,lat0,lat1 ou UF);nome;apelidos
# tipos: p país, e estado do Brasil, c cidade, r região, o oceano/mar, k continente, g polo, l linha
_TABELA = """
p;-10.8;-52.9;Brazil;;Brasil;brasil/brazil
p;-35.4;-65.2;Argentina;;Argentina;argentina
p;-33.4;-70.7;Chile;;Chile;chile
p;-9.2;-75.0;Peru;;Peru;peru
p;4.1;-73.1;Colombia;;Colômbia;colombia
p;7.1;-66.2;Venezuela;;Venezuela;venezuela
p;-16.7;-64.7;Bolivia;;Bolívia;bolivia
p;-23.4;-58.4;Paraguay;;Paraguai;paraguai/paraguay
p;-32.8;-56.0;Uruguay;;Uruguai;uruguai/uruguay
p;-1.5;-78.4;Ecuador;;Equador;equador
p;4.9;-58.9;Guyana;;Guiana;guiana
p;4.1;-55.9;Suriname;;Suriname;suriname
p;39.5;-98.5;United States of America;;Estados Unidos;estados unidos/eua/usa/estados unidos da america/america do norte eua
p;56.0;-106.0;Canada;;Canadá;canada
p;23.6;-102.5;Mexico;;México;mexico
p;22.2;-79.6;Cuba;;Cuba;cuba
p;72.0;-40.0;Greenland;;Groenlândia;groenlandia
p;8.6;-80.1;Panama;;Panamá;panama
p;9.9;-84.1;Costa Rica;;Costa Rica;costa rica
p;15.6;-90.3;Guatemala;;Guatemala;guatemala
p;14.8;-86.6;Honduras;;Honduras;honduras
p;12.9;-85.0;Nicaragua;;Nicarágua;nicaragua
p;13.8;-88.9;El Salvador;;El Salvador;el salvador
p;19.0;-72.4;Haiti;;Haiti;haiti
p;18.9;-70.5;Dominican Rep.;;República Dominicana;republica dominicana
p;18.1;-77.3;Jamaica;;Jamaica;jamaica
p;18.2;-66.5;Puerto Rico;;Porto Rico;porto rico
p;39.6;-8.0;Portugal;;Portugal;portugal
p;40.2;-3.7;Spain;;Espanha;espanha
p;46.6;2.4;France;;França;franca
p;42.8;12.6;Italy;;Itália;italia
p;51.1;10.4;Germany;;Alemanha;alemanha
p;52.8;-1.5;United Kingdom;;Reino Unido;reino unido/gra-bretanha/gra bretanha/gra bretanha
p;52.5;-1.5;United Kingdom;;Inglaterra;inglaterra
p;56.8;-4.2;United Kingdom;;Escócia;escocia
p;53.2;-8.0;Ireland;;Irlanda;irlanda
p;52.2;5.5;Netherlands;;Holanda;holanda/paises baixos
p;50.6;4.6;Belgium;;Bélgica;belgica
p;46.8;8.2;Switzerland;;Suíça;suica
p;47.6;14.1;Austria;;Áustria;austria
p;52.1;19.4;Poland;;Polônia;polonia
p;39.3;22.0;Greece;;Grécia;grecia
p;62.8;16.7;Sweden;;Suécia;suecia
p;61.4;9.5;Norway;;Noruega;noruega
p;64.5;26.0;Finland;;Finlândia;finlandia
p;56.0;9.3;Denmark;;Dinamarca;dinamarca
p;64.9;-18.6;Iceland;;Islândia;islandia
p;61.5;98.0;Russia;;Rússia;russia
p;49.0;31.4;Ukraine;;Ucrânia;ucrania
p;39.0;35.2;Turkey;;Turquia;turquia
p;45.9;24.9;Romania;;Romênia;romenia
p;47.2;19.4;Hungary;;Hungria;hungria
p;49.8;15.5;Czechia;;Tchéquia;tchequia/republica tcheca
p;45.6;16.0;Croatia;;Croácia;croacia
p;44.0;20.8;Serbia;;Sérvia;servia
p;42.7;25.3;Bulgaria;;Bulgária;bulgaria
p;53.7;28.0;Belarus;;Belarus;belarus/bielorrussia
p;26.6;30.0;Egypt;;Egito;egito
p;-29.0;25.0;South Africa;;África do Sul;africa do sul
p;9.6;8.1;Nigeria;;Nigéria;nigeria
p;0.2;37.9;Kenya;;Quênia;quenia
p;8.6;39.6;Ethiopia;;Etiópia;etiopia
p;31.8;-6.3;Morocco;;Marrocos;marrocos
p;28.2;2.6;Algeria;;Argélia;argelia
p;27.0;17.2;Libya;;Líbia;libia
p;15.6;30.0;Sudan;;Sudão;sudao
p;-2.9;23.6;Dem. Rep. Congo;;Congo;congo/republica democratica do congo
p;-12.3;17.5;Angola;;Angola;angola
p;-18.7;35.5;Mozambique;;Moçambique;mocambique
p;-19.4;46.7;Madagascar;;Madagascar;madagascar
p;-6.4;34.9;Tanzania;;Tanzânia;tanzania
p;-22.6;17.2;Namibia;;Namíbia;namibia
p;7.95;-1.0;Ghana;;Gana;gana
p;14.4;-14.5;Senegal;;Senegal;senegal
p;17.5;-4.0;Mali;;Mali;mali
p;17.6;9.4;Niger;;Níger;niger
p;15.4;18.7;Chad;;Chade;chade
p;3.5;45.5;Somalia;;Somália;somalia
p;15.1;-23.6;Cabo Verde;;Cabo Verde;cabo verde
p;35.0;103.0;China;;China;china
p;36.5;138.5;Japan;;Japão;japao
p;22.5;79.0;India;;Índia;india
p;36.4;127.9;South Korea;;Coreia do Sul;coreia do sul/coreia
p;40.2;127.2;North Korea;;Coreia do Norte;coreia do norte
p;-1.0;114.0;Indonesia;;Indonésia;indonesia
p;16.0;121.0;Philippines;;Filipinas;filipinas
p;15.5;101.0;Thailand;;Tailândia;tailandia
p;21.2;105.0;Vietnam;;Vietnã;vietna/vietnam
p;4.0;102.0;Malaysia;;Malásia;malasia
p;24.0;45.0;Saudi Arabia;;Arábia Saudita;arabia saudita/arabia
p;32.5;54.0;Iran;;Irã;ira/irao
p;33.0;43.7;Iraq;;Iraque;iraque
p;31.0;34.85;Israel;;Israel;israel
p;23.9;54.3;United Arab Emirates;;Emirados Árabes;emirados arabes/emirados arabes unidos/emirados
p;29.9;69.3;Pakistan;;Paquistão;paquistao
p;33.9;67.7;Afghanistan;;Afeganistão;afeganistao
p;48.0;67.0;Kazakhstan;;Cazaquistão;cazaquistao
p;46.8;103.0;Mongolia;;Mongólia;mongolia
p;28.3;84.0;Nepal;;Nepal;nepal
p;23.7;90.3;Bangladesh;;Bangladesh;bangladesh
p;7.8;80.7;Sri Lanka;;Sri Lanka;sri lanka
p;35.0;38.5;Syria;;Síria;siria
p;31.2;36.5;Jordan;;Jordânia;jordania
p;23.7;121.0;Taiwan;;Taiwan;taiwan
p;21.0;96.0;Myanmar;;Mianmar;myanmar/mianmar/birmania
p;12.6;104.9;Cambodia;;Camboja;camboja
p;19.0;102.5;Laos;;Laos;laos
p;-25.0;134.0;Australia;;Austrália;australia
p;-42.0;172.5;New Zealand;;Nova Zelândia;nova zelandia
p;-6.0;145.0;Papua New Guinea;;Papua-Nova Guiné;papua nova guine/papua-nova guine
p;-17.8;178.0;Fiji;;Fiji;fiji
p;1.35;103.82;Singapore;6;Singapura;singapura/cingapura
p;-82.0;30.0;Antarctica;;Antártida;antartida/antartica/continente gelado
e;-9.0;-70.5;Brazil;12;Acre;acre
e;-9.6;-36.6;Brazil;27;Alagoas;alagoas
e;1.4;-51.8;Brazil;16;Amapá;amapa
e;-4.2;-64.6;Brazil;13;Amazonas;amazonas/estado do amazonas
e;-12.5;-41.7;Brazil;29;Bahia;bahia
e;-5.2;-39.5;Brazil;23;Ceará;ceara
e;-15.8;-47.8;Brazil;53;Distrito Federal;distrito federal
e;-19.6;-40.6;Brazil;32;Espírito Santo;espirito santo
e;-15.9;-49.6;Brazil;52;Goiás;goias
e;-5.0;-45.3;Brazil;21;Maranhão;maranhao
e;-12.9;-55.9;Brazil;51;Mato Grosso;mato grosso
e;-20.5;-54.8;Brazil;50;Mato Grosso do Sul;mato grosso do sul
e;-18.5;-44.6;Brazil;31;Minas Gerais;minas gerais/minas
e;-4.0;-52.5;Brazil;15;Pará;estado do para
e;-7.1;-36.8;Brazil;25;Paraíba;paraiba
e;-24.6;-51.6;Brazil;41;Paraná;parana
e;-8.4;-37.9;Brazil;26;Pernambuco;pernambuco
e;-7.4;-42.9;Brazil;22;Piauí;piaui
e;-22.2;-42.6;Brazil;33;Rio de Janeiro;estado do rio de janeiro/estado do rio
e;-5.8;-36.6;Brazil;24;Rio Grande do Norte;rio grande do norte
e;-29.7;-53.2;Brazil;43;Rio Grande do Sul;rio grande do sul
e;-10.9;-62.8;Brazil;11;Rondônia;rondonia
e;2.1;-61.4;Brazil;14;Roraima;roraima
e;-27.3;-50.4;Brazil;42;Santa Catarina;santa catarina
e;-22.2;-48.7;Brazil;35;São Paulo;estado de sao paulo/estado de sp
e;-10.6;-37.4;Brazil;28;Sergipe;sergipe
e;-10.2;-48.3;Brazil;17;Tocantins;tocantins
k;-15;-60;;-84,-32,-56,13;América do Sul;america do sul/sul america
k;45;-100;;-170,-52,7,75;América do Norte;america do norte
k;15;-80;;-93,-59,6,24;América Central;america central
k;10;-85;;-170,-34,-56,75;América;america/americas
k;52;15;;-25,45,34,71;Europa;europa
k;2;20;;-20,52,-36,38;África;africa
k;40;90;;25,150,-10,78;Ásia;asia
k;-25;140;;110,180,-48,0;Oceania;oceania
o;0;-160;;120,290,-55,60;Oceano Pacífico;oceano pacifico/pacifico
o;10;-35;;-80,15,-55,65;Oceano Atlântico;oceano atlantico/atlantico
o;-20;80;;35,120,-50,25;Oceano Índico;oceano indico/indico
o;36;17;;-6,36,30,46;Mar Mediterrâneo;mar mediterraneo/mediterraneo
o;15;-75;;-90,-58,8,25;Caribe;caribe/mar do caribe
o;20;38.5;;32,44,12,30;Mar Vermelho;mar vermelho
o;31.5;35.5;Israel;3;Mar Morto;mar morto
o;56;3;;-5,12,50,62;Mar do Norte;mar do norte
o;43;34;;27,42,40,47;Mar Negro;mar negro
o;42;51;;46,56,36,48;Mar Cáspio;mar caspio
o;25;-90;;-98,-80,18,31;Golfo do México;golfo do mexico
o;12;114;;104,122,0,24;Mar da China;mar da china/mar do sul da china
o;11.35;142.2;;14;Fossa das Marianas;fossa das marianas/fossa das marianas
o;-22.8;-43.15;Brazil;1.2;Baía de Guanabara;baia de guanabara
g;84;0;;;Oceano Ártico;oceano artico/artico
g;-65;0;;;Oceano Antártico;oceano antartico/oceano austral
g;89.5;0;;;Polo Norte;polo norte
g;-89.5;0;Antarctica;;Polo Sul;polo sul
r;-4.0;-62.0;Brazil;22;Amazônia;amazonia/floresta amazonica/amazonia brasileira/floresta/selva amazonica
r;-3.2;-60.0;Brazil;18;Rio Amazonas;rio amazonas
r;23.0;13.0;;40;Saara;saara/deserto do saara/sahara
r;28.6;84.0;;16;Himalaia;himalaia/himalaias/cordilheira do himalaia
r;27.99;86.93;Nepal;8;Everest;everest/monte everest
r;-20;-68;;36;Andes;andes/cordilheira dos andes
r;62;105;Russia;45;Sibéria;siberia
r;-46;-69;Argentina;14;Patagônia;patagonia
r;-18;-57;Brazil;8;Pantanal;pantanal
r;-14;-48;Brazil;14;Cerrado;cerrado
r;-8;-39.5;Brazil;14;Nordeste;nordeste
r;-8;-40;Brazil;10;Sertão;sertao
r;-20;-44;Brazil;14;Mata Atlântica;mata atlantica
r;21.3;-89.5;Mexico;9;Yucatán;yucatan/peninsula de yucatan/chicxulub/cratera de chicxulub
r;64;-152;United States of America;22;Alasca;alasca/alaska
r;20.8;-156.3;United States of America;6;Havaí;havai/hawaii
r;37.2;-119.5;United States of America;10;Califórnia;california
r;28.0;-81.7;United States of America;8;Flórida;florida
r;31.2;-99.3;United States of America;12;Texas;texas
r;25.0;-71.0;;14;Triângulo das Bermudas;triangulo das bermudas/bermudas
r;-27.1;-109.4;;6;Ilha de Páscoa;ilha de pascoa
r;-0.8;-91.0;Ecuador;6;Galápagos;galapagos/ilhas galapagos
r;51.27;30.22;Ukraine;6;Chernobyl;chernobyl/chernobil/tchernobil
r;34.39;132.45;Japan;6;Hiroshima;hiroshima
r;32.75;129.88;Japan;6;Nagasaki;nagasaki
r;-6.1;105.42;Indonesia;8;Krakatoa;krakatoa/cracatoa
r;40.75;14.49;Italy;4;Pompeia;pompeia/pompeii
r;40.82;14.43;Italy;4;Vesúvio;vesuvio
r;44.6;-110.5;United States of America;8;Yellowstone;yellowstone
r;36.1;-112.1;United States of America;6;Grand Canyon;grand canyon/grande canyon/grand canion
r;35.36;138.73;Japan;5;Monte Fuji;monte fuji/fuji
r;29.98;31.13;Egypt;8;Pirâmides;piramides/piramides do egito/giza/egito antigo
r;29;45;;30;Oriente Médio;oriente medio
r;10;110;;35;Sudeste Asiático;sudeste asiatico
r;63;15;;20;Escandinávia;escandinavia
r;-2.5;-43.1;Brazil;4;Lençóis Maranhenses;lencois maranhenses
r;-3.85;-32.42;Brazil;3;Fernando de Noronha;fernando de noronha/noronha
r;-1.0;-49.5;Brazil;5;Ilha de Marajó;ilha de marajo/marajo
r;-25.69;-54.44;Brazil;4;Cataratas do Iguaçu;cataratas do iguacu/foz do iguacu/cataratas
l;0;0;;;Linha do Equador;linha do equador/equador terrestre
l;-23.44;0;;;Trópico de Capricórnio;tropico de capricornio
l;23.44;0;;;Trópico de Câncer;tropico de cancer
l;0;0;;lon;Meridiano de Greenwich;meridiano de greenwich/greenwich
c;-23.55;-46.63;Brazil;;São Paulo;sao paulo/sampa/sp
c;-22.91;-43.2;Brazil;;Rio de Janeiro;rio de janeiro/rj
c;-15.79;-47.88;Brazil;;Brasília;brasilia
c;-12.97;-38.5;Brazil;;Salvador;salvador
c;-19.92;-43.94;Brazil;;Belo Horizonte;belo horizonte/bh
c;-3.12;-60.02;Brazil;;Manaus;manaus
c;-8.05;-34.9;Brazil;;Recife;recife
c;-3.73;-38.52;Brazil;;Fortaleza;fortaleza
c;-30.03;-51.23;Brazil;;Porto Alegre;porto alegre
c;-25.43;-49.27;Brazil;;Curitiba;curitiba
c;-1.46;-48.49;Brazil;;Belém;belem
c;-15.6;-56.1;Brazil;;Cuiabá;cuiaba
c;-16.68;-49.25;Brazil;;Goiânia;goiania
c;-27.6;-48.55;Brazil;;Florianópolis;florianopolis/floripa
c;-5.79;-35.21;Brazil;;Natal;natal
c;-2.53;-44.3;Brazil;;São Luís;sao luis
c;-9.67;-35.74;Brazil;;Maceió;maceio
c;-20.32;-40.34;Brazil;;Vitória;vitoria
c;-23.96;-46.33;Brazil;;Santos;santos
c;-22.91;-47.06;Brazil;;Campinas;campinas
c;40.71;-74.0;United States of America;;Nova York;nova york/nova iorque/new york
c;34.05;-118.24;United States of America;;Los Angeles;los angeles
c;38.9;-77.04;United States of America;;Washington;washington
c;41.88;-87.63;United States of America;;Chicago;chicago
c;25.76;-80.19;United States of America;;Miami;miami
c;36.17;-115.14;United States of America;;Las Vegas;las vegas
c;37.77;-122.42;United States of America;;São Francisco;san francisco/sao francisco
c;29.76;-95.37;United States of America;;Houston;houston
c;42.36;-71.06;United States of America;;Boston;boston
c;47.61;-122.33;United States of America;;Seattle;seattle
c;28.54;-81.38;United States of America;;Orlando;orlando
c;29.95;-90.07;United States of America;;Nova Orleans;nova orleans
c;21.31;-157.86;United States of America;;Honolulu;honolulu
c;43.65;-79.38;Canada;;Toronto;toronto
c;49.28;-123.12;Canada;;Vancouver;vancouver
c;19.43;-99.13;Mexico;;Cidade do México;cidade do mexico
c;21.16;-86.85;Mexico;;Cancún;cancun
c;23.11;-82.37;Cuba;;Havana;havana
c;51.51;-0.13;United Kingdom;;Londres;londres
c;55.95;-3.19;United Kingdom;;Edimburgo;edimburgo
c;48.86;2.35;France;;Paris;paris
c;43.3;5.37;France;;Marselha;marselha
c;41.9;12.5;Italy;;Roma;roma
c;45.44;12.32;Italy;;Veneza;veneza
c;45.46;9.19;Italy;;Milão;milao
c;40.85;14.27;Italy;;Nápoles;napoles
c;52.52;13.4;Germany;;Berlim;berlim
c;48.14;11.58;Germany;;Munique;munique
c;40.42;-3.7;Spain;;Madri;madri/madrid
c;41.39;2.17;Spain;;Barcelona;barcelona
c;38.72;-9.14;Portugal;;Lisboa;lisboa
c;55.76;37.62;Russia;;Moscou;moscou
c;52.37;4.9;Netherlands;;Amsterdã;amsterda/amsterdam
c;50.85;4.35;Belgium;;Bruxelas;bruxelas
c;46.2;6.14;Switzerland;;Genebra;genebra
c;47.38;8.54;Switzerland;;Zurique;zurique
c;48.21;16.37;Austria;;Viena;viena
c;50.08;14.44;Czechia;;Praga;praga
c;52.23;21.01;Poland;;Varsóvia;varsovia
c;50.45;30.52;Ukraine;;Kiev;kiev/kyiv/kiev
c;59.33;18.07;Sweden;;Estocolmo;estocolmo
c;59.91;10.75;Norway;;Oslo;oslo
c;60.17;24.94;Finland;;Helsinque;helsinque
c;55.68;12.57;Denmark;;Copenhague;copenhague
c;53.35;-6.26;Ireland;;Dublin;dublin
c;37.98;23.73;Greece;;Atenas;atenas
c;41.01;28.98;Turkey;;Istambul;istambul
c;35.68;139.69;Japan;;Tóquio;toquio/tokyo
c;34.69;135.5;Japan;;Osaka;osaka
c;35.01;135.77;Japan;;Quioto;quioto/kyoto
c;39.9;116.4;China;;Pequim;pequim
c;31.23;121.47;China;;Xangai;xangai
c;22.32;114.17;China;;Hong Kong;hong kong
c;37.57;126.98;South Korea;;Seul;seul
c;28.61;77.21;India;;Nova Délhi;nova delhi/delhi/nova deli
c;19.08;72.88;India;;Mumbai;mumbai/bombaim
c;13.76;100.5;Thailand;;Bangcoc;bangcoc/bangkok
c;21.03;105.85;Vietnam;;Hanói;hanoi
c;-6.21;106.85;Indonesia;;Jacarta;jacarta
c;14.6;120.98;Philippines;;Manila;manila
c;25.03;121.57;Taiwan;;Taipé;taipe
c;27.72;85.32;Nepal;;Katmandu;katmandu
c;35.69;51.39;Iran;;Teerã;teera
c;33.31;44.36;Iraq;;Bagdá;bagda
c;24.71;46.68;Saudi Arabia;;Riad;riad
c;21.39;39.86;Saudi Arabia;;Meca;meca
c;25.2;55.27;United Arab Emirates;;Dubai;dubai
c;25.29;51.53;Qatar;;Doha;doha
c;31.77;35.21;Israel;;Jerusalém;jerusalem
c;30.04;31.24;Egypt;;Cairo;cairo
c;33.57;-7.59;Morocco;;Casablanca;casablanca
c;-33.92;18.42;South Africa;;Cidade do Cabo;cidade do cabo
c;-26.2;28.05;South Africa;;Joanesburgo;joanesburgo
c;6.52;3.38;Nigeria;;Lagos;lagos
c;-1.29;36.82;Kenya;;Nairóbi;nairobi
c;9.03;38.74;Ethiopia;;Adis Abeba;adis abeba
c;-8.84;13.23;Angola;;Luanda;luanda
c;-25.97;32.57;Mozambique;;Maputo;maputo
c;-33.87;151.21;Australia;;Sydney;sydney/sidney
c;-37.81;144.96;Australia;;Melbourne;melbourne
c;-36.85;174.76;New Zealand;;Auckland;auckland
c;-34.6;-58.38;Argentina;;Buenos Aires;buenos aires
c;-33.45;-70.67;Chile;;Santiago;santiago
c;-12.05;-77.04;Peru;;Lima;lima
c;4.71;-74.07;Colombia;;Bogotá;bogota
c;10.48;-66.9;Venezuela;;Caracas;caracas
c;-0.18;-78.47;Ecuador;;Quito;quito
c;-16.5;-68.15;Bolivia;;La Paz;la paz
c;-34.9;-56.16;Uruguay;;Montevidéu;montevideu
c;-25.26;-57.58;Paraguay;;Assunção;assuncao
"""


@dataclass
class Conhecido:
    tipo: str
    lat: float
    lon: float
    pais: str
    extra: str
    nome: str


def _carregar_tabela() -> dict[str, Conhecido]:
    out: dict[str, Conhecido] = {}
    for li in _TABELA.strip().splitlines():
        partes = li.split(";")
        if len(partes) < 7:
            continue
        tipo, lat, lon, pais, extra, nome, apelidos = partes[:7]
        k = Conhecido(tipo, float(lat), float(lon), pais, extra, nome)
        for a in apelidos.split("/"):
            a = _chave(a)
            if a and a not in out:
                out[a] = k
    return out


_ARTIGOS = re.compile(r"^(?:o|a|os|as|no|na|nos|nas|em|ao|aos|do|da|dos|das|de|pelo|pela|pelos|pelas|lá|la|aqui|"
                      r"todo|toda|todos|todas|inteiro|inteira)\s+")


def _chave(s: str) -> str:
    s = _sa(s)
    s = re.sub(r"[\"'“”‘’!?.:()\[\]]", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" ,-")
    for _ in range(3):
        s = _ARTIGOS.sub("", s)
    s = re.sub(r"\s+(?:inteiro|inteira|todo|toda)$", "", s)
    return s.strip()


CONHECIDOS: dict[str, Conhecido] = {}
CONHECIDOS.update(_carregar_tabela())
MUNDO = {"mundo", "planeta", "planeta terra", "terra", "mundo todo", "mundo inteiro", "planeta inteiro", "globo",
         "terra inteira", "todo o planeta", "o planeta", "world", "earth", "o mundo", "a terra"}
UF_CODIGO = {"11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO", "21": "MA",
             "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL", "28": "SE", "29": "BA",
             "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR", "42": "SC", "43": "RS", "50": "MS",
             "51": "MT", "52": "GO", "53": "DF"}


@dataclass
class Lugar:
    nome: str                       # como aparece na etiqueta
    lat: float
    lon: float
    tipo: str = "c"                 # p e c r o k g l m (mundo)
    pais: str = ""                  # o país no mapa (para pintar)
    uf: str = ""                    # o código do estado (IBGE) para pintar o estado
    caixa: tuple | None = None      # (lon0, lon1, lat0, lat1) para enquadrar
    abertura: float = 0.0           # graus em volta do ponto, para enquadrar
    linha: str = ""                 # "lat" | "lon" (linha do equador, trópicos, Greenwich)


def achar_conhecido(texto: str) -> Conhecido | None:
    k = _chave(texto)
    if not k:
        return None
    if k in CONHECIDOS:
        return CONHECIDOS[k]
    primeira = _chave(k.split(",")[0])
    if primeira in CONHECIDOS:
        return CONHECIDOS[primeira]
    for pref in ("cidade de ", "cidade do ", "pais ", "regiao de ", "regiao do ", "regiao da ", "ilha de ",
                 "deserto de ", "deserto do ", "litoral de ", "litoral do ", "costa de ", "costa do ", "sul de ",
                 "sul do ", "norte de ", "norte do ", "centro de ", "centro do ", "interior de ", "interior do "):
        if primeira.startswith(pref) and _chave(primeira[len(pref):]) in CONHECIDOS:
            return CONHECIDOS[_chave(primeira[len(pref):])]
    return None


def resolver_lugar(texto: str, ctx: Any = None, foco: "Lugar | None" = None) -> Lugar | None:
    """'Japão', 'Tóquio', 'Varginha, MG', 'Oceano Pacífico', 'mundo'... -> Lugar (ou None)."""
    bruto = re.sub(r"\s+", " ", str(texto or "")).strip(" .;,")
    if not bruto:
        return None
    k = _chave(bruto)
    if k in MUNDO:
        return Lugar("Mundo", 0.0, -30.0, "m", caixa=(-180.0, 180.0, -60.0, 80.0))
    m = re.search(r"@\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)", bruto)
    if m:
        nome = re.sub(r"@.*$", "", bruto).strip(" ,") or "?"
        return Lugar(nome, float(m.group(1)), float(m.group(2)), "c", abertura=8.0)
    kn = achar_conhecido(bruto)
    if kn is not None and ("," not in bruto or _confere_resto(kn, bruto)):
        return _de_conhecido(kn)
    if ctx is None or getattr(ctx, "http_json", None) is None and not _no_cache(bruto, ctx):
        return _de_conhecido(kn) if kn is not None else None
    if kn is None and not _parece_lugar(bruto):
        return None                                   # "janeiro de 1996", "urso"... não vão para o mapa
    consulta = bruto
    if "," not in bruto and foco is not None and foco.tipo in ("p", "e") and foco.nome:
        consulta = f"{bruto}, {foco.nome}"            # "Cuiabá" com o foco no Brasil -> "Cuiabá, Brasil"
    pt = None
    try:
        pt = FA.geocodificar(consulta, ctx) if ("," in consulta) else _geo_mundo(consulta, ctx)
    except Exception:  # noqa: BLE001
        pt = None
    if pt is None:
        return _de_conhecido(kn) if kn is not None else None
    nome = bruto.split(",")[0].strip()
    return Lugar(nome[:1].upper() + nome[1:], pt[0], pt[1], "c", abertura=8.0)


def _parece_lugar(texto: str) -> bool:
    """Só procura no mapa (pela internet) o que parece nome de lugar: com letra maiúscula, sem número, curto."""
    t = re.sub(r"^[\s\"'“”(]+", "", texto or "")
    t = re.sub(r"^(?:o|a|os|as|no|na|nos|nas|em|ao|do|da|de)\s+", "", t)
    if not t or re.search(r"\d", t) or len(t.split()) > 6 or "|" in t or "->" in t:
        return False
    return t[0].isupper()


def _no_cache(texto: str, ctx: Any) -> bool:
    try:
        import json
        arq = Path(ctx.cache) / "lugares.json"
        return arq.exists() and texto.strip().lower() in json.loads(arq.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return False


def _confere_resto(kn: Conhecido, bruto: str) -> bool:
    """'Tóquio, Japão' confere com Tóquio; 'Paris, Texas' não."""
    resto = _chave(bruto.split(",", 1)[1])
    if not resto:
        return True
    pais = CONHECIDOS.get(resto)
    if pais is not None and pais.tipo in ("p", "e", "k", "r"):
        return pais.pais == kn.pais or pais.tipo == "k" or (pais.tipo == "e" and kn.pais == "Brazil")
    if resto.upper() in FA.UF_NOME and kn.pais == "Brazil":
        return True
    return False


def _geo_mundo(lugar: str, ctx: Any) -> tuple[float, float] | None:
    """Como o fabrica_anim.geocodificar, mas procurando no mundo todo (sem dar preferência ao Brasil)."""
    import json
    import time
    import urllib.parse
    arq = Path(ctx.cache) / "lugares.json"
    try:
        cache = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}
    except Exception:  # noqa: BLE001
        cache = {}
    chave = "mundo:" + lugar.strip().lower()
    if chave in cache:
        v = cache[chave]
        return (v[0], v[1]) if v else None
    if getattr(ctx, "http_json", None) is None:
        return None
    achado = None
    try:
        time.sleep(1.1)
        url = "https://nominatim.openstreetmap.org/search?format=json&limit=1&q=" + urllib.parse.quote(lugar)
        res = ctx.http_json(url, {"Accept-Language": "pt-BR"})
        if res:
            achado = (float(res[0]["lat"]), float(res[0]["lon"]))
    except Exception:  # noqa: BLE001
        return None             # 3.3: falha de internet não fica guardada como "lugar que não existe"
    cache[chave] = list(achado) if achado else None
    try:
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return achado


def _de_conhecido(kn: Conhecido) -> Lugar:
    lg = Lugar(kn.nome, kn.lat, kn.lon, kn.tipo, kn.pais)
    ex = kn.extra.strip()
    if kn.tipo == "e":
        lg.uf, lg.abertura = ex, 0.0
    elif kn.tipo == "l":
        lg.linha = "lon" if ex == "lon" else "lat"
    elif "," in ex:
        a = [float(x) for x in ex.split(",")]
        lg.caixa = (a[0], a[1], a[2], a[3])
    elif ex:
        lg.abertura = float(ex)
    elif kn.tipo == "c":
        lg.abertura = 7.0
    return lg


# ====================================================================== o que a cena pede
ICONES_ROTA = ("aviao", "navio", "foguete", "meteoro", "onda", "passaro", "carro", "pessoa", "peixe", "nuvem",
               "ovni", "fogo", "chuva", "dinheiro", "celular")
GIRAM_NA_ROTA = ("aviao", "foguete", "meteoro", "ovni", "passaro")
VERBOS_COBRIR = ("cobre", "cobrem", "cobrir", "cobrindo", "cobriu", "cobrisse", "espalha", "espalham", "espalhar",
                 "espalhando", "inunda", "inundam", "inundar", "inundando", "alaga", "alagam", "alagar", "alagando",
                 "invade", "invadem", "domina", "toma conta", "tomam conta", "engole", "afunda", "afundam",
                 "afundar", "submerso", "submersa", "covers", "spreads", "floods")
VERBOS_DESTAQUE = ("destaque", "destacar", "destacado", "destacada", "pinta", "pintar", "marca", "marcar",
                   "acende", "brilha")
COR_MATERIAL = {"gelo": (226, 244, 255), "neve": (240, 248, 255), "gota": (60, 150, 240), "onda": (60, 150, 240),
                "chuva": (90, 160, 240), "fogo": (255, 120, 50), "vulcao": (255, 110, 40), "arvore": (60, 170, 80),
                "flor": (90, 190, 90), "pessoa": (255, 160, 110), "dinheiro": (110, 200, 110),
                "explosao": (255, 150, 50), "nuvem": (230, 236, 248), "termometro": (255, 110, 70),
                "raio": (255, 224, 80)}
PALAVRAS_AGUA = ("agua", "mar ", "mar sobe", "oceano", "inunda", "alaga", "afunda", "submers")
STOP = {"para", "pelo", "pela", "com", "sem", "uma", "uns", "umas", "que", "isso", "esse", "essa", "mais", "menos",
        "muito", "tudo", "todo", "toda", "aqui", "onde", "como", "quando", "depois", "antes", "entre", "sobre",
        "mundo", "terra", "lugar", "parte", "lado", "cidade", "estado", "pais"}


@dataclass
class Elemento:
    tipo: str                                   # icone | rota | pino | texto | regiao | circulo | linha
    lugares: list = field(default_factory=list)  # [Lugar]
    icone: str = ""
    acao: str = "entrar"
    qtd: int = 1
    texto: str = ""
    efeito: str = ""                            # destaque | cobrir
    cor: tuple = AMARELO
    raio_km: float = 0.0
    chaves: tuple = ()
    chaves_lugar: tuple = ()                    # o nome do lugar na fala (vale mais que o nome da coisa)
    acao_chaves: tuple = ()
    t0: float = 0.0
    tm: float = 0.0
    dur: float = 1.6                            # rota: o tempo da viagem
    rotulo: str = ""                            # o nome do lugar (etiqueta pequena)
    mostra_rotulo: bool = True
    rotulo_fim: bool = True                     # rota: o nome de onde ela chega


@dataclass
class PlanoMapa:
    foco: list = field(default_factory=list)    # [Lugar] (onde a câmera vai)
    elementos: list = field(default_factory=list)
    globo: bool = False
    avisos: list = field(default_factory=list)


def _icones_de(texto: str) -> list[tuple[int, str]]:
    import fabrica_cenas as FC
    return FC._achar(texto, FC._T_ICONES)


def _acoes_de(texto: str) -> list[tuple[int, str]]:
    import fabrica_cenas as FC
    return FC._achar(texto, FC._T_ACOES)


def _chaves_icone(ic: str) -> tuple:
    import fabrica_cenas as FC
    out = set()
    for sin, chave in FC._T_ICONES:
        if chave == ic and " " not in sin and len(sin) >= 3:
            out.add(sin[:6])
    if ic == "pessoa":
        out |= {"pessoa", "gente", "humano", "popula", "habita"}
    return tuple(sorted(out))


def _chaves_lugar(lg: Lugar | None, bruto: str = "") -> tuple:
    out = []
    for w in re.findall(r"[A-Za-zÀ-ú]{4,}", (lg.nome if lg else "") + " " + (bruto or "")):
        s = _sa(w)
        if s not in STOP and s[:6] not in out:
            out.append(s[:6])
    return tuple(out)


def _chaves_acao(acao: str) -> tuple:
    import fabrica_cenas as FC
    return tuple(sorted({sin[:5] for sin, ch in FC._T_ACOES if ch == acao and " " not in sin and len(sin) >= 3}))


_PREP = re.compile(r"\s+(?:em|no|na|nos|nas|sobre|pelo|pela|pelos|pelas|perto\s+d[oae]s?|dentro\s+d[oae]s?|"
                   r"em\s+cima\s+d[oae]s?|acima\s+d[oae]s?|ao\s+lado\s+d[oae]s?|at[eé]|in|on|over)\s+", re.I)
_SETA = re.compile(r"\s*(?:->|→|=>|➜|➔)\s*")
_KM = re.compile(r"(\d+(?:[.,]\d+)?)\s*(mil\s+)?(km|quil[oô]metros?)\b", re.I)


def _material(icone: str, texto: str) -> tuple:
    if icone in COR_MATERIAL:
        return COR_MATERIAL[icone]
    s = " " + _sa(texto) + " "
    if any(p in s for p in PALAVRAS_AGUA):
        return (60, 150, 240)
    if "areia" in s or "deserto" in s:
        return (240, 206, 130)
    if "gelo" in s or "neve" in s or "congel" in s:
        return (226, 244, 255)
    return AMARELO


def interpretar(spec: str, fala: str = "", ctx: Any = None) -> PlanoMapa:
    """'Brasil | meteoro cai em Cuiabá | "45 °C" em Cuiabá' -> PlanoMapa (lugares já resolvidos)."""
    plano = PlanoMapa()
    partes = [p.strip() for p in re.split(r"\s*[|;\n]\s*", str(spec or "")) if p.strip()]
    if not partes:
        partes = ["mundo"]
    cache: dict[str, Lugar | None] = {}

    def lugar(txt: str, avisar: bool = False) -> Lugar | None:
        k = _chave(txt)
        if k not in cache:
            cache[k] = resolver_lugar(txt, ctx, plano.foco[0] if plano.foco else None)
        if cache[k] is None and k and avisar:
            aviso = f"mapa: não achei '{txt.strip()}' no mapa"
            if aviso not in plano.avisos:
                plano.avisos.append(aviso)
        return cache[k]

    for i, p in enumerate(partes):
        els = _elementos_da_parte(p, lugar, foco_livre=(i == 0))
        if els is None:                         # só lugar(es): é o foco
            for pedaco in _SETA.split(p):
                lg = lugar(pedaco, avisar=True)
                if lg is not None:
                    plano.foco.append(lg)
            continue
        plano.elementos.extend(els)
    if not plano.foco:                          # sem foco escrito: os lugares das coisas
        for el in plano.elementos:
            for lg in el.lugares:
                if lg not in plano.foco:
                    plano.foco.append(lg)
    if not plano.foco:
        plano.foco = [Lugar("Mundo", 0.0, -30.0, "m", caixa=(-180.0, 180.0, -60.0, 80.0))]
    rota = next((el for el in plano.elementos if el.tipo == "rota"), None)
    for el in plano.elementos:                  # coisas sem lugar: no foco (o texto vai no fim da rota)
        if not el.lugares:
            el.lugares = [rota.lugares[-1]] if (el.tipo == "texto" and rota is not None) else [plano.foco[0]]
    for lg in plano.foco:                       # a linha do equador (ou um trópico) como foco: a linha aparece
        if lg.tipo == "l" and not any(lg in el.lugares for el in plano.elementos):
            plano.elementos.insert(0, Elemento("linha", [lg], chaves=_chaves_lugar(lg)))
    marcados = {id(lg) for el in plano.elementos if el.tipo != "texto" for lg in el.lugares}
    pontuais = [lg for lg in plano.foco if lg.tipo in ("c", "r", "e", "p", "o") and id(lg) not in marcados]
    if len(plano.foco) == 1 and pontuais:       # o foco sem nada em cima dele: o pino (ou o país pintado)
        lg = pontuais[0]
        el = Elemento("pino" if lg.tipo in ("c", "r") else "regiao", [lg], efeito="destaque",
                      chaves=_chaves_lugar(lg))
        plano.elementos.insert(0, el)
    # o nome do lugar aparece só na primeira vez que ele é citado (e não para um lugar colado em outro já com nome)
    vistos: set[str] = set()
    for el in plano.elementos:
        for lg in el.lugares:
            if lg.tipo in ("m", "l") or lg.nome in vistos:
                continue
            for el2 in plano.elementos:
                if el2 is el:
                    break
                for lg2 in el2.lugares:
                    if lg2.tipo not in ("m", "l") and lg2.nome != lg.nome and lg.tipo in ("c", "r", "p") and \
                            _dist_graus((lg.lat, lg.lon), (lg2.lat, lg2.lon)) < 3.5:
                        vistos.add(lg.nome)
    for el in plano.elementos:
        lg = el.lugares[0] if el.lugares else None
        if lg is None or lg.tipo in ("m", "l") or el.tipo == "texto":
            el.mostra_rotulo = False
            continue
        nomes = [x.nome for x in el.lugares if x.tipo not in ("m", "l")]
        el.rotulo = lg.nome
        if el.tipo == "rota":
            el.rotulo_fim = bool(nomes) and nomes[-1] not in vistos
            el.mostra_rotulo = el.mostra_rotulo and bool(nomes) and nomes[0] not in vistos
        else:
            el.mostra_rotulo = el.mostra_rotulo and any(n not in vistos for n in nomes)
        vistos.update(nomes)
    plano.globo = _pede_globo(plano)
    return plano


# palavras que não são desenho nas cenas, mas viram um no mapa: (desenho, o que ele faz)
MAPA_SIN = {"calor": ("termometro", "esquentar"), "quente": ("termometro", "esquentar"),
            "onda de calor": ("termometro", "esquentar"), "seca": ("termometro", "esquentar"),
            "frio": ("neve", "congelar"), "congelante": ("neve", "congelar"), "nevasca": ("neve", "congelar"),
            "terremoto": ("terremoto", "tremer"), "tremor": ("terremoto", "tremer"), "sismo": ("terremoto", "tremer"),
            "furacao": ("furacao", "girar"), "tufao": ("furacao", "girar"), "ciclone": ("furacao", "girar"),
            "tornado": ("tornado", "girar"), "tempestade": ("raio", "entrar"), "enchente": ("gota", "entrar"),
            "inundacao": ("gota", "entrar"), "petroleo": ("gota", "entrar"), "cratera": ("explosao", "entrar"),
            "impacto": ("explosao", "explodir"), "radiacao": ("alerta", "pulsar"), "nuclear": ("bomba", "explodir")}
_RE_NUM = re.compile(r"(?:quase\s+|mais\s+de\s+|uns\s+|umas\s+|cerca\s+de\s+)?\d[\d.,]*\s*(?:mil\s+|milh(?:[aã]o|[oõ]es)\s+|"
                     r"bilh(?:[aã]o|[oõ]es)\s+|trilh(?:[aã]o|[oõ]es)\s+)?(?:de\s+)?(?:km/h|km²|km|°\s*c|graus|metros|m|%|"
                     r"pessoas|habitantes|anos|vezes|toneladas|litros|mortos|casas|pr[eé]dios)?", re.I)


def numero_do_texto(texto: str) -> str:
    """'8 milhões de pessoas em São Paulo' -> '8 milhões de pessoas' (o número com a unidade, curto)."""
    for m in _RE_NUM.finditer(texto or ""):
        v = re.sub(r"\s+", " ", m.group(0)).strip(" ,.")
        if re.fullmatch(r"(1[5-9]\d\d|20\d\d)", v):         # ano sozinho não é medida
            continue
        if re.search(r"\d", v):
            return v[:28]
    return ""


def _separar(texto: str, prep: re.Pattern, lugar: Any) -> tuple[str, str]:
    """'onda gigante do Japão' -> ('onda gigante', 'Japão'): tenta cada "de/em..." da direita para a esquerda até
    o que vem depois dele ser um lugar."""
    t = " " + texto
    for m in reversed(list(prep.finditer(t))):
        cand = t[m.end():].strip()
        if cand and lugar(cand) is not None:
            return t[:m.start()].strip(), cand
    return texto, ""


_DE_PREP = re.compile(r"\s+(?:de|do|da|dos|das|saindo\s+d[eoa]s?|vindo\s+d[eoa]s?|from)\s+", re.I)


def _desenho_mapa(texto: str) -> tuple[str, str]:
    """O desenho e o que ele faz numa parte da cena (com as palavras que só o mapa entende: calor, frio...)."""
    ics = _icones_de(texto)
    acs = _acoes_de(texto)
    ic = ics[0][1] if ics else ""
    acao = acs[0][1] if acs else ""
    s = " " + _sa(texto) + " "
    if not ic or ic in ("terra",):
        for k in sorted(MAPA_SIN, key=len, reverse=True):
            if f" {k} " in s:
                ic, ac2 = MAPA_SIN[k]
                acao = acao or ac2
                break
    if ic == "multidao":
        ic = "pessoa"
    return ic, acao or "entrar"


def _elementos_da_parte(p: str, lugar: Any, foco_livre: bool) -> list[Elemento] | None:
    """Uma parte da cena -> as coisas no mapa. None quando a parte é só um lugar (o foco)."""
    txt = p.strip()
    aspas = re.findall(r"[\"“”]([^\"“”]{1,40})[\"“”]", txt)
    sem_aspas = re.sub(r"[\"“”][^\"“”]{1,40}[\"“”]", " ", txt).strip()
    s = _sa(sem_aspas)
    k_todo = _chave(sem_aspas)
    ic, acao = _desenho_mapa(sem_aspas)
    tem_verbo = bool(_acoes_de(sem_aspas))
    # ---- só um lugar (o foco, ou um pino no meio)
    if not aspas and not _SETA.search(sem_aspas) and (k_todo in MUNDO or (not ic and not tem_verbo)):
        lg_todo = lugar(sem_aspas)
        if lg_todo is not None:
            if foco_livre:
                return None
            if lg_todo.tipo == "m":
                return []
            return [Elemento("pino" if lg_todo.tipo in ("c", "r", "o") else "regiao", [lg_todo], efeito="destaque",
                             chaves=_chaves_lugar(lg_todo, sem_aspas))]
    # ---- rota: "coisa de A -> B"
    if _SETA.search(sem_aspas):
        pedacos = [x.strip() for x in _SETA.split(sem_aspas) if x.strip()]
        if len(pedacos) >= 2:
            ic_r, lugar_a = "", pedacos[0]
            if lugar(pedacos[0]) is None:
                ic_r, _ac = _desenho_mapa(pedacos[0])
                _esq, dir_ = _separar(pedacos[0], _DE_PREP, lugar)
                lugar_a = dir_ or re.sub(r"^\S+\s*", "", pedacos[0])
            lgs = [lugar(lugar_a, True)] + [lugar(x, True) for x in pedacos[1:]]
            lgs = [x for x in lgs if x is not None]
            if len(lgs) >= 2:
                if not ic_r and not foco_livre:
                    ic_r = "aviao"
                return [Elemento("rota", lgs, icone=ic_r, texto=aspas[0] if aspas else "",
                                 chaves=(_chaves_icone(ic_r) if ic_r else ()) + _chaves_lugar(lgs[0], lugar_a),
                                 chaves_lugar=_chaves_lugar(lgs[0], lugar_a))]
    # ---- onde fica: "coisa ... em LUGAR"
    lugar_txt, resto = "", sem_aspas
    m_dest = re.search(r"(?i)\s+em\s+(destaque|evid[eê]ncia)\s*$", sem_aspas)
    if m_dest:
        lugar_txt, resto = sem_aspas[:m_dest.start()].strip(), "destaque"
        if lugar(lugar_txt) is None:
            lugar_txt = ""
    else:
        resto, lugar_txt = _separar(sem_aspas, _PREP, lugar)
        resto = resto if lugar_txt else sem_aspas

    def _tem(v: str) -> bool:
        return re.search(r"(?<![a-z])" + re.escape(v) + r"(?![a-z])", s) is not None
    verbo_cobrir = next((v for v in VERBOS_COBRIR if _tem(v)), "")
    verbo_dest = "" if verbo_cobrir else next((v for v in VERBOS_DESTAQUE if _tem(v)), "")
    if not lugar_txt and (verbo_cobrir or verbo_dest):
        verbo = verbo_cobrir or verbo_dest
        m_v = re.search(r"(?i)(?<![A-Za-zÀ-ú])" + re.escape(verbo) + r"(?![A-Za-zÀ-ú])", sem_aspas)
        cands = [sem_aspas[m_v.end():], sem_aspas[:m_v.start()]] if m_v else []
        for cand in cands:
            cand = re.sub(r"(?i)^\s*(?:o|a|os|as|todo|toda|todos|todas)\s+", "", cand.strip())
            if cand and lugar(cand) is not None:
                lugar_txt = cand
                break
        if verbo_dest and lugar_txt:
            ic = ""                              # "destaque Japão": só pinta
    lg = lugar(lugar_txt, True) if lugar_txt else None
    lugares = [lg] if lg is not None and lg.tipo != "m" else []
    num = numero_do_texto(resto if lugar_txt else sem_aspas)
    els: list[Elemento] = []
    if not ic and not aspas and not lugar_txt and not (verbo_cobrir or verbo_dest):
        texto = num or sem_aspas.strip()
        if not texto:
            return []
        return [Elemento("texto", [], texto=texto[:40],
                         chaves=(("#num",) if re.search(r"\d", texto) else ()) + _chaves_lugar(None, texto))]
    qtd = 1
    if acao == "multiplicar" or re.search(r"\b(pessoas|gente|multidao|populacao|humanos|milhoes|bilhoes|mil)\b", s):
        qtd, acao = 7, ("entrar" if acao == "multiplicar" else acao)
    km = _KM.search(sem_aspas)
    raio = 0.0
    if km:
        raio = float(km.group(1).replace(".", "").replace(",", ".")) * (1000 if km.group(2) else 1)
    ch_lugar = _chaves_lugar(lg, lugar_txt)
    if verbo_cobrir or verbo_dest or resto == "destaque":
        el = Elemento("regiao", lugares, icone=ic, efeito="cobrir" if verbo_cobrir else "destaque",
                      cor=_material(ic, sem_aspas) if verbo_cobrir else AMARELO,
                      chaves=ch_lugar + (_chaves_icone(ic) if ic else ()), chaves_lugar=ch_lugar)
        els.append(el)
        if ic and verbo_cobrir:                 # a coisa que cobre também aparece no lugar
            els.append(Elemento("icone", lugares, icone=ic, acao=acao if acao not in ("sumir",) else "entrar",
                                chaves=el.chaves, mostra_rotulo=False))
    elif re.search(r"\b(circulo|area|raio|zona)\b", s) and raio > 0 and not ic:
        els.append(Elemento("circulo", lugares, raio_km=raio, texto=f"{_fmt_km(raio)} km",
                            chaves=ch_lugar + ("#num",)))
        num = ""
    elif ic:
        el = Elemento("icone", lugares, icone=ic, acao=acao, qtd=qtd if ic not in ("terra",) else 1,
                      chaves=_chaves_icone(ic) + ch_lugar, chaves_lugar=ch_lugar,
                      acao_chaves=_chaves_acao(acao) if acao != "entrar" else ())
        els.append(el)
        if raio > 0:
            els.append(Elemento("circulo", lugares, raio_km=raio, texto=f"{_fmt_km(raio)} km",
                                chaves=("#num",) + el.chaves))
            num = ""
    elif lugares and not aspas:
        els.append(Elemento("pino", lugares, chaves=ch_lugar))
    for a in aspas:
        els.append(Elemento("texto", lugares, texto=a.strip(), chaves=(("#num",) if re.search(r"\d", a) else ())
                            + _chaves_lugar(None, a), mostra_rotulo=False))
    if num and not aspas:                       # "8 milhões de pessoas em SP": o número vira uma etiqueta
        els.append(Elemento("texto", lugares, texto=num, chaves=("#num",), mostra_rotulo=False))
    return els


def _fmt_km(v: float) -> str:
    if v >= 1000 and abs(v - round(v, -2)) < 1:
        s = f"{int(round(v)):,}".replace(",", ".")
        return s
    return (f"{v:.0f}" if abs(v - round(v)) < 0.05 else f"{v:.1f}".replace(".", ","))


def _pede_globo(plano: PlanoMapa) -> bool:
    lgs = list(plano.foco) + [lg for el in plano.elementos for lg in el.lugares]
    if any(lg.tipo in ("m", "g") for lg in plano.foco):
        return True
    if any(lg.tipo == "g" for lg in lgs):
        return True
    if any(lg.tipo == "l" and lg.linha == "lat" for lg in plano.foco):
        return False
    pts = [(lg.lat, lg.lon) for lg in lgs if lg.tipo not in ("m", "l")]
    if len(pts) >= 2:
        maior = max(_dist_graus(a, b) for i, a in enumerate(pts) for b in pts[i + 1:])
        if maior > 75:                       # lugares muito longe um do outro: o globo
            return True
    if any(lg.tipo == "o" and lg.caixa and (lg.caixa[1] - lg.caixa[0]) > 120 for lg in plano.foco):
        return True                          # o Pacífico inteiro fica melhor no globo
    return False


def _dist_graus(a: tuple[float, float], b: tuple[float, float]) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    c = math.sin(la1) * math.sin(la2) + math.cos(la1) * math.cos(la2) * math.cos(lo2 - lo1)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


# ====================================================================== a geografia (países e estados)
@dataclass
class Pais:
    nome: str
    aneis: list                                  # [[(lon, lat), ...], ...]
    cor: tuple
    caixa: tuple                                 # (lon0, lon1, lat0, lat1) do maior pedaço
    centro: tuple                                # (lat, lon) do maior pedaço (onde vai o nome)
    globo: list = field(default_factory=list)    # anéis simplificados para o globo: [[(A, B, C), ...]]


DESERTOS = {"Egypt", "Libya", "Algeria", "Mauritania", "Mali", "Niger", "Chad", "Sudan", "W. Sahara", "Saudi Arabia",
            "Yemen", "Oman", "United Arab Emirates", "Qatar", "Kuwait", "Iraq", "Jordan", "Turkmenistan", "Namibia",
            "Somalia", "Somaliland", "Djibouti", "Eritrea", "Mongolia", "Bahrain"}
GELO = {"Antarctica", "Greenland", "Fr. S. Antarctic Lands", "Heard I. and McDonald Is.", "S. Geo. and the Is."}
VERDES = [(132, 206, 112), (150, 214, 108), (118, 198, 122), (162, 218, 118), (140, 204, 98), (124, 210, 140)]


def _cor_pais(nome: str, lat: float) -> tuple:
    if nome in GELO:
        return (236, 246, 255)
    if nome == "Australia":
        return (238, 182, 112)
    if nome in DESERTOS:
        return (242, 208, 134) if (sum(map(ord, nome)) % 2) else (236, 198, 122)
    base = VERDES[sum(map(ord, nome)) % len(VERDES)]
    if abs(lat) > 58:                              # tundra: mais pálido
        return _mix(base, (214, 230, 214), 0.45)
    return base


def _caixa_pts(pts: Sequence[tuple[float, float]]) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), max(xs), min(ys), max(ys)


def _area(anel: Sequence[tuple[float, float]]) -> float:
    a = 0.0
    for i in range(len(anel)):
        x1, y1 = anel[i - 1]
        x2, y2 = anel[i]
        a += x1 * y2 - x2 * y1
    return abs(a) / 2


def _desembrulhar(anel: Sequence, lon0: float) -> list[tuple[float, float]]:
    return FA._desembrulhar([[float(p[0]), float(p[1])] for p in anel], lon0)


def _anel_perto(anel: Sequence, lon_c: float) -> list[tuple[float, float]]:
    """O anel inteiro (sem rasgar na linha de 180°) e do lado do mundo mais perto de lon_c."""
    pts = _desembrulhar(anel, float(anel[0][0]))
    xs = [x for x, _y in pts]
    meio = (min(xs) + max(xs)) / 2
    desl = round((lon_c - meio) / 360.0) * 360.0
    return [(x + desl, y) for x, y in pts] if desl else pts


_MUNDO: dict[str, list[Pais]] = {}
_ESTADOS: dict[str, dict[str, list]] = {}


def paises(ctx: Any) -> list[Pais]:
    """Os países do mundo (Natural Earth), com a cor do desenho; guardados na memória."""
    chave = str(getattr(ctx, "cache", ""))
    if chave in _MUNDO:
        return _MUNDO[chave]
    out: list[Pais] = []
    for p in FA.malha_mundo(ctx) or []:
        aneis = [[(float(x), float(y)) for x, y in a] for a in p["aneis"] if len(a) >= 3]
        if not aneis:
            continue
        maior = max(aneis, key=lambda a: _area(_desembrulhar(a, a[0][0])))
        mu = _desembrulhar(maior, maior[0][0])
        cx0, cx1, cy0, cy1 = _caixa_pts(mu)
        centro = ((cy0 + cy1) / 2, (cx0 + cx1) / 2)
        out.append(Pais(p["nome"], aneis, _cor_pais(p["nome"], centro[0]), (cx0, cx1, cy0, cy1), centro))
    _MUNDO[chave] = out
    return out


def estados_br(ctx: Any) -> dict[str, list]:
    """Os estados do Brasil (IBGE): {código: [anéis]}."""
    import json
    chave = str(getattr(ctx, "cache", ""))
    if chave in _ESTADOS:
        return _ESTADOS[chave]
    out: dict[str, list] = {}
    try:
        FA.malha_brasil(ctx)                      # baixa e guarda no cache, se ainda não tiver
        dados = json.loads((Path(ctx.cache) / "brasil_uf.json").read_text(encoding="utf-8"))
        for ft in dados.get("features", []):
            cod = str((ft.get("properties") or {}).get("codarea") or "")
            geo = ft.get("geometry") or {}
            polis = [geo.get("coordinates") or []] if geo.get("type") == "Polygon" else (geo.get("coordinates") or [])
            for poli in polis:
                if poli and len(poli[0]) >= 3:
                    out.setdefault(cod, []).append([(float(x), float(y)) for x, y in poli[0]])
    except Exception:  # noqa: BLE001
        out = {}
    _ESTADOS[chave] = out
    return out


def _simplificar(anel: Sequence[tuple[float, float]], tol: float) -> list[tuple[float, float]]:
    out = [anel[0]]
    for p in anel[1:]:
        if abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) >= tol:
            out.append(p)
    return out if len(out) >= 4 else []


def _unit(lat: float, lon: float) -> tuple[float, float, float]:
    la, lo = math.radians(lat), math.radians(lon)
    return (math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la))


def _preparar_globo(lista: list[Pais]) -> None:
    for p in lista:
        if p.globo:
            continue
        for a in p.aneis:
            cx0, cx1, cy0, cy1 = _caixa_pts(_desembrulhar(a, a[0][0]))
            if (cx1 - cx0) + (cy1 - cy0) < 0.9 and p.nome not in ("Singapore",):
                continue                             # ilhotas somem no globo
            s = _simplificar(a, 0.45)
            if s:
                us = [_unit(lat, lon) for lon, lat in s]
                p.globo.append(([u[0] for u in us], [u[1] for u in us], [u[2] for u in us]))


# ====================================================================== desenhos prontos (sprites)
@lru_cache(maxsize=64)
def _etiqueta_img(texto: str, tam: int, fundo: tuple, cor: tuple, caminho: str) -> Image.Image:
    f = FA.fonte(Path(caminho) if caminho else None, tam)
    d0 = ImageDraw.Draw(Image.new("L", (8, 8)))
    x0, y0, x1, y1 = d0.textbbox((0, 0), texto, font=f, anchor="lt")
    tw, th = x1 - x0, y1 - y0
    px, py = int(tam * 0.42), int(tam * 0.26)
    w, h = int(tw + 2 * px), int(th + 2 * py)
    b = max(4, tam // 9)
    im = Image.new("RGBA", (w + 2 * b + 8, h + 2 * b + 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = min(h // 2, int(tam * 0.5))
    d.rounded_rectangle([b + 6, b + 8, b + w + 6, b + h + 8], radius=r, fill=(20, 10, 30, 90))   # sombra
    d.rounded_rectangle([0 + 2, 0 + 2, w + 2 * b + 2, h + 2 * b + 2], radius=r + b, fill=TINTA + (255,))
    d.rounded_rectangle([b + 2, b + 2, b + w + 2, b + h + 2], radius=r, fill=fundo + (255,))
    d.rounded_rectangle([b + 2 + r * 0.3, b + 2 + h * 0.12, b + w + 2 - r * 0.3, b + 2 + h * 0.28], radius=4,
                        fill=_mix(fundo, (255, 255, 255), 0.45) + (150,))
    # 3.3: centralizado pela tinta das letras (antes, pela caixa da fonte: o texto ficava torto na bolha)
    d.text(FTX.origem_centrada(texto, f, b + 2 + w / 2, b + 2 + h / 2), texto, font=f, fill=cor + (255,), anchor="la")
    return im


def etiqueta(texto: str, tam: int, ctx: Any, fundo: tuple = (255, 255, 255), cor: tuple = TINTA) -> Image.Image:
    caminho = str(getattr(ctx, "fonte", "") or "")
    im = _etiqueta_img(texto.upper(), int(tam), tuple(fundo), tuple(cor), caminho)
    if im.width > W - 60:
        k = (W - 60) / im.width
        im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
    return im


@lru_cache(maxsize=8)
def _pino_img(alt: int, cor: tuple) -> Image.Image:
    S = 3
    w, h = int(alt * 0.78), alt
    im = Image.new("RGBA", (w * S + 20, h * S + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, r = (w * S + 20) / 2, w * S * 0.42
    cy = 10 + r + 4
    ponta = (cx, h * S + 8)
    b = 7 * S / 2
    # contorno
    d.ellipse([cx - r - b, cy - r - b, cx + r + b, cy + r + b], fill=TINTA)
    d.polygon([(cx - r * 0.78 - b, cy + r * 0.55), (cx + r * 0.78 + b, cy + r * 0.55), (ponta[0], ponta[1] + b)],
              fill=TINTA)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=cor)
    d.polygon([(cx - r * 0.78, cy + r * 0.55), (cx + r * 0.78, cy + r * 0.55), ponta], fill=cor)
    d.ellipse([cx - r * 0.42, cy - r * 0.42, cx + r * 0.42, cy + r * 0.42], fill=(255, 255, 255))
    d.ellipse([cx - r * 0.62, cy - r * 0.78, cx - r * 0.18, cy - r * 0.5], fill=_mix(cor, (255, 255, 255), 0.55))
    return im.resize((w + 7, h + 7), Image.LANCZOS)


@lru_cache(maxsize=2)
def _rosa_img(tam: int) -> Image.Image:
    S = 3
    n = tam * S
    im = Image.new("RGBA", (n + 40, n + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = (n + 40) / 2
    r = n / 2
    d.ellipse([c - r * 0.78, c - r * 0.78, c + r * 0.78, c + r * 0.78], fill=TINTA)
    d.ellipse([c - r * 0.7, c - r * 0.7, c + r * 0.7, c + r * 0.7], fill=(255, 246, 222))
    for k in range(8):
        a = -math.pi / 2 + k * math.pi / 4
        comp = r * (0.98 if k % 2 == 0 else 0.62)
        larg = r * 0.16
        pa = (c + comp * math.cos(a), c + comp * math.sin(a))
        pb = (c + larg * math.cos(a + math.pi / 2), c + larg * math.sin(a + math.pi / 2))
        pc = (c + larg * math.cos(a - math.pi / 2), c + larg * math.sin(a - math.pi / 2))
        d.polygon([pa, pb, (c, c), pc], fill=TINTA)
        cor = (232, 64, 72) if k == 0 else ((120, 120, 140) if k % 2 == 0 else (190, 190, 205))
        enc = 0.8
        pa2 = (c + comp * enc * math.cos(a), c + comp * enc * math.sin(a))
        pb2 = (c + larg * enc * math.cos(a + math.pi / 2), c + larg * enc * math.sin(a + math.pi / 2))
        pc2 = (c + larg * enc * math.cos(a - math.pi / 2), c + larg * enc * math.sin(a - math.pi / 2))
        d.polygon([pa2, pb2, (c, c), pc2], fill=cor)
    d.ellipse([c - r * 0.1, c - r * 0.1, c + r * 0.1, c + r * 0.1], fill=TINTA)
    f = FA.fonte(None, int(r * 0.34))
    try:
        d.text((c, c - r * 1.0), "N", font=f, fill=TINTA, anchor="md")
    except Exception:  # noqa: BLE001
        pass
    return im.resize((tam + 14, tam + 14), Image.LANCZOS)


@lru_cache(maxsize=4)
def _nuvem_img(larg: int) -> Image.Image:
    S = 2
    w, h = larg * S, int(larg * 0.62) * S
    im = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    bolas = [(0.25, 0.62, 0.22), (0.45, 0.42, 0.3), (0.7, 0.55, 0.24), (0.55, 0.7, 0.22)]
    b = 6 * S
    for bx, by, br in bolas:
        d.ellipse([10 + (bx - br) * w - b, 10 + by * h - br * w - b, 10 + (bx + br) * w + b, 10 + by * h + br * w + b],
                  fill=TINTA)
    for bx, by, br in bolas:
        d.ellipse([10 + (bx - br) * w, 10 + by * h - br * w, 10 + (bx + br) * w, 10 + by * h + br * w],
                  fill=(250, 252, 255))
    d.ellipse([10 + 0.34 * w, 10 + 0.2 * h, 10 + 0.46 * w, 10 + 0.3 * h], fill=(255, 255, 255))
    return im.resize((larg + 10, int(larg * 0.62) + 10), Image.LANCZOS)


def _colar(im: Image.Image, spr: Image.Image, x: float, y: float, esc: float = 1.0, ang: float = 0.0,
           alfa: float = 1.0) -> None:
    if esc <= 0.02 or alfa <= 0.02:
        return
    if abs(esc - 1) > 0.01:
        spr = spr.resize((max(1, int(spr.width * esc)), max(1, int(spr.height * esc))), Image.BILINEAR)
    if abs(ang) > 0.5:
        spr = spr.rotate(ang, resample=Image.BICUBIC, expand=True)
    if alfa < 0.995:
        spr = spr.copy()
        spr.putalpha(spr.getchannel("A").point(lambda v: int(v * alfa)))
    im.paste(spr, (int(x - spr.width / 2), int(y - spr.height / 2)), spr)


# ====================================================================== a câmera do mapa plano
class MapaPlano:
    """O mapa plano: desenhado uma vez (em alta) e mostrado com um zoom do longe até o enquadramento final."""

    def __init__(self, plano: PlanoMapa, lista: list[Pais], ctx: Any, dur: float, semente: int,
                 desenhar: bool = True):
        self.dur, self.ctx = dur, ctx
        self.rnd = random.Random(semente)
        lgs = list(plano.foco) + [lg for el in plano.elementos for lg in el.lugares]
        lgs = [lg for lg in lgs if lg.tipo not in ("m",)]
        pts = [lg for lg in lgs if lg.tipo != "l"]
        if pts:
            ang = [math.radians(lg.lon) for lg in pts]
            self.lon_c = math.degrees(math.atan2(sum(math.sin(a) for a in ang), sum(math.cos(a) for a in ang)))
        else:
            self.lon_c = -50.0
        caixas = []
        for lg in (plano.foco if any(x.tipo not in ("m", "l") for x in plano.foco) else pts):
            if lg.tipo in ("m",):
                continue
            caixas.append(self._caixa_lugar(lg, lista))
        for el in plano.elementos:
            for lg in el.lugares:
                if lg.tipo in ("m", "l"):
                    continue
                lon = self._lon(lg.lon)
                caixas.append((lon - 2.5, lon + 2.5, lg.lat - 2.0, lg.lat + 2.0))
        if not caixas:
            caixas = [(self.lon_c - 30, self.lon_c + 30, -20, 30)]
        x0 = min(c[0] for c in caixas)
        x1 = max(c[1] for c in caixas)
        y0 = max(-80.0, min(c[2] for c in caixas))
        y1 = min(84.0, max(c[3] for c in caixas))
        # folga para as etiquetas e os desenhos em volta
        mx, my = max(1.2, (x1 - x0) * 0.12), max(1.0, (y1 - y0) * 0.14)
        x0, x1, y0, y1 = x0 - mx, x1 + mx, y0 - my * 0.8, y1 + my * 1.4
        lat_c = (y0 + y1) / 2
        self.k = max(0.3, math.cos(math.radians(max(-70.0, min(70.0, lat_c)))))
        vw, vh = VIEW[2] - VIEW[0], VIEW[3] - VIEW[1]
        larg, alt = (x1 - x0) * self.k, (y1 - y0)
        if larg / alt > vw / vh:                    # mais largo que a tela: aumenta a altura
            falta = larg * vh / vw - alt
            y0, y1 = y0 - falta / 2, y1 + falta / 2
        else:
            falta = (alt * vw / vh - larg) / self.k
            x0, x1 = x0 - falta / 2, x1 + falta / 2
        if (y1 - y0) < 6.0:                          # perto demais: nem dá para ver onde é
            ex = (6.0 - (y1 - y0)) / 2
            y0, y1 = y0 - ex, y1 + ex
            ex2 = ex * vw / vh / self.k
            x0, x1 = x0 - ex2, x1 + ex2
        self.fim = (x0, x1, y0, y1)
        # de longe: uns 3x maior (sem passar do mundo), já do formato da tela (em pé)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        meia_l = min(180.0, max((x1 - x0) * 1.6, 22.0 / self.k))
        meia_a = min(85.0, max((y1 - y0) * 1.6, meia_l * self.k * H / W) * 1.15)
        meia_l = min(180.0, max(meia_l, meia_a * W / H / self.k) * 1.15)
        ini = (cx - meia_l, cx + meia_l, max(-85.0, cy - meia_a), min(86.0, cy + meia_a))
        self.ini = ini
        # resolução do desenho: no enquadramento final, ~1 pixel do desenho por pixel da tela
        px = vw / max(0.5, (x1 - x0) * self.k)
        lado_max = 4300
        px = min(px, lado_max / max(1.0, (ini[1] - ini[0]) * self.k), lado_max / max(1.0, ini[3] - ini[2]))
        self.px = px
        self.marg = 40
        self.mw = int((ini[1] - ini[0]) * self.k * px + 2 * self.marg)
        self.mh = int((ini[3] - ini[2]) * px + 2 * self.marg)
        self.lista = lista
        self.t_z0, self.t_z1 = 0.1, min(1.35, max(0.75, dur * 0.28))
        if desenhar:
            self.preparar()

    def altura(self) -> float:
        """Quantos graus de latitude o enquadramento final precisa (mais que o mundo: melhor o globo)."""
        return self.fim[3] - self.fim[2]

    def preparar(self) -> None:
        """Desenha o mapa parado (a parte demorada; uma vez por cena)."""
        ctx = self.ctx
        vw, vh = VIEW[2] - VIEW[0], VIEW[3] - VIEW[1]
        px = self.px
        self.estados = estados_br(ctx) if self._ve_brasil() else {}
        self.est = self._desenhar()
        self.mips = [self.est]
        for _ in range(2):
            ult = self.mips[-1]
            if ult.width < 600:
                break
            self.mips.append(ult.resize((ult.width // 2, ult.height // 2), Image.LANCZOS))
        fx0, fx1, fy0, fy1 = self.fim
        self.cf = self.proj((fx0 + fx1) / 2, (fy0 + fy1) / 2)
        self.s_ini = max(W / self.mw, H / self.mh) * 1.16
        self.s_fim = min(vw / max(1.0, (fx1 - fx0) * self.k * px), vh / max(1.0, (fy1 - fy0) * px))
        self.s_fim = max(self.s_fim, self.s_ini * 1.05)
        self.sy = (VIEW[1] + VIEW[3]) / 2
        self.tremor = (0.0, 0.0)
        self.ondas = self._lugares_agua(28)

    # ---- geografia
    def _lon(self, lon: float) -> float:
        while lon - self.lon_c > 180:
            lon -= 360
        while lon - self.lon_c < -180:
            lon += 360
        return lon

    def _caixa_lugar(self, lg: Lugar, lista: list[Pais]) -> tuple:
        lon = self._lon(lg.lon)
        if lg.caixa:
            a0, a1, b0, b1 = lg.caixa
            meio = self._lon((a0 + a1) / 2)
            return (meio - (a1 - a0) / 2, meio + (a1 - a0) / 2, b0, b1)
        if lg.tipo == "l":
            return (lon - 30, lon + 30, lg.lat - 18, lg.lat + 18)
        if lg.tipo == "p" and lg.pais:
            p = next((x for x in lista if x.nome == lg.pais), None)
            if p is not None:
                a0, a1, b0, b1 = p.caixa
                meio = self._lon((a0 + a1) / 2)
                larg = min(70.0, a1 - a0)
                c = (meio - larg / 2, meio + larg / 2, max(b0, lg.lat - 35), min(b1, lg.lat + 35))
                return (min(c[0], lon - 2), max(c[1], lon + 2), min(c[2], lg.lat - 2), max(c[3], lg.lat + 2))
        if lg.tipo == "e" and lg.uf:
            aneis = estados_br(self.ctx).get(lg.uf) if self.ctx is not None else None
            if aneis:
                xs = [x for a in aneis for x, _y in a]
                ys = [y for a in aneis for _x, y in a]
                return (self._lon(min(xs)), self._lon(max(xs)), min(ys), max(ys))
        meia = (lg.abertura or 6.0) / 2
        return (lon - meia, lon + meia, lg.lat - meia * 0.8, lg.lat + meia * 0.8)

    def _ve_brasil(self) -> bool:
        x0, x1, y0, y1 = self.fim
        return x1 - x0 < 75 and x0 < self._lon(-34) and x1 > self._lon(-74) and y0 < 5 and y1 > -34

    def proj(self, lon: float, lat: float) -> tuple[float, float]:
        return self._proj_cru(self._lon(lon), lat)

    def _proj_cru(self, lon: float, lat: float) -> tuple[float, float]:
        """Sem trazer a longitude para perto do centro (os anéis já vêm inteiros, de _anel_perto)."""
        return ((lon - self.ini[0]) * self.k * self.px + self.marg, (self.ini[3] - lat) * self.px + self.marg)

    # ---- o desenho parado
    def _desenhar(self) -> Image.Image:
        mw, mh = self.mw, self.mh
        im = Image.new("RGB", (mw, mh), MAR_PLANO)
        d = ImageDraw.Draw(im, "RGBA")
        lw = max(2, int(round(5 * min(1.6, max(0.7, self.px / 22)))))
        passo = 10 if (self.ini[1] - self.ini[0]) > 60 else 5
        for lo in range(int(self.ini[0] // passo * passo), int(self.ini[1]) + passo, passo):
            x = self.proj(lo, 0)[0]
            d.line([(x, 0), (x, mh)], fill=(255, 255, 255, 34), width=2)
        for la in range(int(self.ini[2] // passo * passo), int(self.ini[3]) + passo, passo):
            y = self.proj(self.lon_c, la)[1]
            d.line([(0, y), (mw, y)], fill=(255, 255, 255, 34), width=2)
        rnd = random.Random(7)
        for _ in range(int(mw * mh / 60000)):           # marolinhas paradas
            x, y = rnd.uniform(0, mw), rnd.uniform(0, mh)
            r = rnd.uniform(9, 16)
            d.arc([x - r, y - r * 0.6, x + r, y + r * 0.6], 200, 340, fill=(255, 255, 255, 70), width=3)
        vis = []
        x0, x1, y0, y1 = self.ini
        for p in self.lista:
            for a in p.aneis:
                pts = _anel_perto(a, self.lon_c)
                bx0, bx1, by0, by1 = _caixa_pts(pts)
                if bx1 < x0 - 2 or bx0 > x1 + 2 or by1 < y0 - 2 or by0 > y1 + 2:
                    continue
                vis.append((p, [self._proj_cru(x, y) for x, y in pts]))
        som = max(3, int(lw * 1.6))
        for _p, xy in vis:                              # a sombra da terra no mar
            d.polygon([(x + som, y + som * 1.2) for x, y in xy], fill=(30, 84, 170, 120))
        for _p, xy in vis:                              # o contorno grosso (só sobra o de fora: a costa)
            d.line(xy + [xy[0]], fill=TINTA, width=lw * 2, joint="curve")
        for p, xy in vis:
            d.polygon(xy, fill=p.cor)
        for p, xy in vis:                               # sombra chapada embaixo de cada país (luz de cima)
            d.line([(x, y + lw * 0.9) for x, y in xy] + [(xy[0][0], xy[0][1] + lw * 0.9)],
                   fill=_mix(p.cor, (40, 80, 40), 0.25) + (70,), width=max(1, lw // 2))
        for _p, xy in vis:                              # as fronteiras, finas
            d.line(xy + [xy[0]], fill=TINTA + (150,), width=max(1, lw // 2))
        if self.estados:
            for aneis in self.estados.values():
                for a in aneis:
                    xy = [self._proj_cru(x, y) for x, y in _anel_perto(a, self.lon_c)]
                    d.line(xy + [xy[0]], fill=TINTA + (90,), width=max(1, lw // 3))
        return im.filter(ImageFilter.GaussianBlur(0.6))

    def _lugares_agua(self, n: int) -> list[tuple[float, float, float]]:
        out = []
        rnd = random.Random(11)
        tent = 0
        while len(out) < n and tent < n * 20:
            tent += 1
            x, y = rnd.uniform(0, self.mw), rnd.uniform(0, self.mh)
            r, g, b = self.est.getpixel((int(x), int(y)))
            if b > 200 and r < 140:
                out.append((x, y, rnd.uniform(0, 6.28)))
        return out

    # ---- a câmera
    def camera(self, t: float) -> tuple[float, float, float]:
        e = _ease_io((t - self.t_z0) / max(0.1, self.t_z1 - self.t_z0))
        s = math.exp(math.log(self.s_ini) + (math.log(self.s_fim) - math.log(self.s_ini)) * e)
        if t > self.t_z1:
            s *= 1 + 0.035 * (t - self.t_z1) / max(0.5, self.dur - self.t_z1)
        wx = self.mw / 2 + (self.cf[0] - self.mw / 2) * e + self.tremor[0] / s
        wy = self.mh / 2 + (self.cf[1] - self.mh / 2) * e + self.tremor[1] / s
        return s, wx, wy

    def tela(self, lat: float, lon: float, t: float) -> tuple[float, float, float]:
        s, wx, wy = self.camera(t)
        x, y = self.proj(lon, lat)
        return (x - wx) * s + W / 2, (y - wy) * s + self.sy, 1.0

    def anel_tela(self, anel: Sequence[tuple[float, float]], t: float) -> list[tuple[float, float]]:
        s, wx, wy = self.camera(t)
        out = []
        for lon, lat in _anel_perto(anel, self.lon_c):
            x, y = self._proj_cru(lon, lat)
            out.append(((x - wx) * s + W / 2, (y - wy) * s + self.sy))
        return out

    def px_por_km(self, lat: float, t: float) -> float:
        s, _wx, _wy = self.camera(t)
        return self.px * s / 111.32

    def transformar(self, img: Image.Image, f: int, t: float, fundo: Any = 0) -> Image.Image:
        """Uma camada desenhada no espaço do mapa parado (f = quantas vezes menor) -> a tela no tempo t."""
        s, wx, wy = self.camera(t)
        af = (1 / (s * f), 0, (wx - (W / 2) / s) / f, 0, 1 / (s * f), (wy - self.sy / s) / f)
        return img.transform((W, H), Image.AFFINE, af, resample=Image.BILINEAR, fillcolor=fundo)

    def base(self, t: float) -> Image.Image:
        s, wx, wy = self.camera(t)
        nivel = 0
        while nivel + 1 < len(self.mips) and s * (2 ** (nivel + 1)) <= 1.25:
            nivel += 1
        img = self.mips[nivel]
        f = 2 ** nivel
        af = (1 / (s * f), 0, (wx - (W / 2) / s) / f, 0, 1 / (s * f), (wy - self.sy / s) / f)
        im = img.transform((W, H), Image.AFFINE, af, resample=Image.BILINEAR, fillcolor=MAR_PLANO)
        d = ImageDraw.Draw(im, "RGBA")
        for x, y, fase in self.ondas:                   # marolinhas mexendo
            sx, sy = (x - wx) * s + W / 2, (y - wy) * s + self.sy
            if -40 < sx < W + 40 and -40 < sy < H + 40:
                a = int(110 * (0.5 + 0.5 * math.sin(t * 1.7 + fase)))
                r = 15
                dx = 6 * math.sin(t * 1.2 + fase)
                d.arc([sx + dx - r, sy - r * 0.55, sx + dx + r, sy + r * 0.55], 200, 340, fill=(255, 255, 255, a),
                      width=4)
        return im


# ====================================================================== o globo
class Globo:
    """A Terra de desenho girando: vira para cada lugar quando ele é citado."""

    def __init__(self, plano: PlanoMapa, lista: list[Pais], ctx: Any, dur: float, semente: int, alvos: list):
        self.dur, self.ctx = dur, ctx
        self.lista = lista
        _preparar_globo(lista)
        self.cx, self.cy = GLOBO_C
        self.R = GLOBO_R
        self.tremor = (0.0, 0.0)
        self.alvos = alvos                       # [(t, lat, lon)] para onde a câmera vira e quando
        self.fundo = self._fundo(semente)
        self.luz = self._luz()
        self.estrelas = [(random.Random(semente + i).uniform(0, W), random.Random(semente * 3 + i).uniform(0, H),
                          random.Random(i).uniform(0, 6.28)) for i in range(40)]
        self.grade = []
        for lo in range(-180, 180, 30):
            self.grade.append([_unit(la, lo) for la in range(-90, 91, 6)])
        for la in (-60, -30, 0, 30, 60):
            self.grade.append([_unit(la, lo) for lo in range(-180, 181, 6)])

    def _fundo(self, semente: int) -> Image.Image:
        g = Image.linear_gradient("L").resize((W, H))
        im = Image.composite(Image.new("RGB", (W, H), (40, 20, 74)), Image.new("RGB", (W, H), (12, 10, 36)), g)
        d = ImageDraw.Draw(im, "RGBA")
        rnd = random.Random(semente)
        for _ in range(260):
            x, y, r = rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(1.0, 2.8)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rnd.randint(90, 230)))
        glow = Image.new("L", (W, H), 0)
        ImageDraw.Draw(glow).ellipse([self.cx - self.R - 60, self.cy - self.R - 60, self.cx + self.R + 60,
                                      self.cy + self.R + 60], fill=160)
        glow = glow.filter(ImageFilter.GaussianBlur(46))
        im.paste(Image.new("RGB", (W, H), (110, 190, 255)), (0, 0), glow)
        return im

    def _luz(self) -> Image.Image:
        """O sombreado por cima do globo (luz vindo de cima, à esquerda) e o contorno grosso."""
        n = 2 * self.R + 40
        im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        c, R = n / 2, self.R
        sombra = Image.new("L", (n, n), 0)
        ImageDraw.Draw(sombra).ellipse([c - R * 0.9 - R * 0.42, c - R * 0.9 - R * 0.42, c + R * 0.9 - R * 0.42,
                                        c + R * 0.9 - R * 0.42], fill=255)
        sombra = ImageChops.invert(sombra.filter(ImageFilter.GaussianBlur(R * 0.22)))
        disco = Image.new("L", (n, n), 0)
        ImageDraw.Draw(disco).ellipse([c - R, c - R, c + R, c + R], fill=255)
        sombra = ImageChops.multiply(sombra, disco).point(lambda v: int(v * 0.42))
        im.paste((20, 10, 60, 255), (0, 0), sombra)
        brilho = Image.new("L", (n, n), 0)
        ImageDraw.Draw(brilho).ellipse([c - R * 0.62, c - R * 0.7, c - R * 0.12, c - R * 0.32], fill=110)
        brilho = ImageChops.multiply(brilho.filter(ImageFilter.GaussianBlur(R * 0.08)), disco)
        cam = Image.new("RGBA", (n, n), (255, 255, 255, 0))
        cam.putalpha(brilho)
        im = Image.alpha_composite(im, cam)
        d = ImageDraw.Draw(im)
        d.ellipse([c - R - 5, c - R - 5, c + R + 5, c + R + 5], outline=TINTA + (255,), width=10)
        return im

    # ---- para onde a câmera olha
    def vista(self, t: float) -> tuple[float, float]:
        alvos = self.alvos
        if not alvos:
            return 12.0, -40.0 + 8 * t
        t1, la1, lo1 = alvos[0]
        ini = (max(-50.0, min(55.0, la1 - 8)), lo1 - 55.0)
        chegada = max(0.9, min(t1, 1.6))
        if t <= chegada:
            e = _ease_io(t / chegada)
            return _interp_vista(ini, (la1, lo1), e)
        atual = (la1, lo1)
        tt = chegada
        for (tk, la, lo) in alvos[1:]:
            ini_k = max(tt, tk - 0.75)
            if t < ini_k:
                break
            e = _ease_io((t - ini_k) / max(0.2, tk - ini_k + 0.05))
            if e < 1:
                return _interp_vista(atual, (la, lo), e)
            atual, tt = (la, lo), tk
        return atual[0], atual[1] + 2.5 * max(0.0, t - tt) / max(1.0, self.dur)

    def proj(self, u: tuple[float, float, float], v: tuple) -> tuple[float, float, float]:
        A, B, C = u
        s0, c0, sf, cf = v
        x = B * c0 - A * s0
        q = A * c0 + B * s0
        y = cf * C - sf * q
        z = sf * C + cf * q
        return x, y, z

    def _v(self, t: float) -> tuple:
        la, lo = self.vista(t)
        return (math.sin(math.radians(lo)), math.cos(math.radians(lo)), math.sin(math.radians(la)),
                math.cos(math.radians(la)))

    def tela(self, lat: float, lon: float, t: float) -> tuple[float, float, float]:
        x, y, z = self.proj(_unit(lat, lon), self._v(t))
        cx, cy = self.cx + self.tremor[0], self.cy + self.tremor[1]
        return cx + x * self.R, cy - y * self.R, _lim((z + 0.05) / 0.25)

    def _anel(self, us: Any, v: tuple, R: float, ox: float, oy: float) -> list[tuple[float, float]] | None:
        """Os pontos do anel na tela; os de trás do globo vão para a borda (o desenho "dobra" na beirada)."""
        if isinstance(us, tuple):
            As, Bs, Cs = us
        else:
            As, Bs, Cs = [u[0] for u in us], [u[1] for u in us], [u[2] for u in us]
        s0, c0, sf, cf = v
        pts = []
        vis = False
        for A, B, C in zip(As, Bs, Cs):
            x = B * c0 - A * s0
            q = A * c0 + B * s0
            y = cf * C - sf * q
            if sf * C + cf * q >= 0:
                vis = True
                pts.append((ox + x * R, oy - y * R))
            else:
                n = math.sqrt(x * x + y * y) or 1e-6
                pts.append((ox + x / n * R, oy - y / n * R))
        return pts if vis else None

    def anel_tela(self, anel: Sequence[tuple[float, float]], t: float) -> list[tuple[float, float]]:
        v = self._v(t)
        us = [_unit(lat, lon) for lon, lat in _simplificar(anel, 0.3) or anel]
        p = self._anel(us, v, self.R, self.cx + self.tremor[0], self.cy + self.tremor[1])
        return p or []

    def px_por_km(self, lat: float, t: float) -> float:
        return self.R / 6371.0

    def _mar(self) -> tuple[Image.Image, Image.Image]:
        S = 2
        n = 2 * self.R + 40
        R = self.R * S
        o = n * S / 2
        g = Image.radial_gradient("L").resize((int(R * 2.6), int(R * 2.6)))
        mar = Image.composite(Image.new("RGB", g.size, (56, 128, 226)), Image.new("RGB", g.size, (126, 204, 255)), g)
        cv = Image.new("RGB", (n * S, n * S), (0, 0, 0))
        cv.paste(mar, (int(o - R * 1.45), int(o - R * 1.45)))
        mask = Image.new("L", (n * S, n * S), 0)
        ImageDraw.Draw(mask).ellipse([o - R, o - R, o + R, o + R], fill=255)
        return cv, mask.resize((n, n), Image.LANCZOS)

    def base(self, t: float, cores: dict | None = None) -> Image.Image:
        if not hasattr(self, "_mar2"):
            self._mar2, self._mask = self._mar()
        im = self.fundo.copy()
        d = ImageDraw.Draw(im, "RGBA")
        for x, y, f in self.estrelas:                    # estrelas piscando
            a = int(180 * max(0.0, math.sin(t * 2.2 + f)))
            if a > 20:
                d.line([(x - 6, y), (x + 6, y)], fill=(255, 255, 255, a), width=2)
                d.line([(x, y - 6), (x, y + 6)], fill=(255, 255, 255, a), width=2)
        S = 2
        R = self.R * S
        n = 2 * self.R + 40
        o = n * S / 2
        cv = self._mar2.copy()
        dc = ImageDraw.Draw(cv, "RGBA")
        v = self._v(t)
        for linha in self.grade:                          # paralelos e meridianos
            seg = []
            for u in linha:
                x, y, z = self.proj(u, v)
                if z > 0:
                    seg.append((o + x * R, o - y * R))
                else:
                    if len(seg) > 1:
                        dc.line(seg, fill=(255, 255, 255, 46), width=3)
                    seg = []
            if len(seg) > 1:
                dc.line(seg, fill=(255, 255, 255, 46), width=3)
        cores = cores or {}
        aneis = []
        for p in self.lista:
            cor = cores.get(p.nome, p.cor)
            for us in p.globo:
                pts = self._anel(us, v, R, o, o)
                if pts:
                    aneis.append((cor, pts))
        terra = Image.new("L", cv.size, 0)
        dt = ImageDraw.Draw(terra)
        for _cor, pts in aneis:
            dc.polygon([(x + 7, y + 9) for x, y in pts], fill=(24, 70, 160, 110))
            dt.polygon(pts, fill=255)
        borda = terra.filter(ImageFilter.GaussianBlur(4)).point(lambda q: 255 if q > 14 else 0)
        cv.paste(TINTA, (0, 0), borda)                    # a costa: contorno grosso
        for cor, pts in aneis:
            dc.polygon(pts, fill=cor)
        for _cor, pts in aneis:
            dc.line(pts + [pts[0]], fill=TINTA + (140,), width=3)
        globo = cv.resize((n, n), Image.BOX)
        ox, oy = int(self.cx + self.tremor[0] - n / 2), int(self.cy + self.tremor[1] - n / 2)
        im.paste(globo, (ox, oy), self._mask)
        im.paste(self.luz, (ox, oy), self.luz)
        return im


def _interp_vista(a: tuple[float, float], b: tuple[float, float], e: float) -> tuple[float, float]:
    la0, lo0 = a
    la1, lo1 = b
    while lo1 - lo0 > 180:
        lo1 -= 360
    while lo1 - lo0 < -180:
        lo1 += 360
    return la0 + (la1 - la0) * e, lo0 + (lo1 - lo0) * e


# ====================================================================== quando cada coisa aparece (junto com a fala)
def palavras_rel(c: Any) -> list[tuple[float, float, str]]:
    ini = float(getattr(c, "inicio", 0.0) or 0.0)
    out = []
    for a, b, w in (getattr(c, "palavras", None) or []):
        p = _sa(re.sub(r"[^\wÀ-ú.,°%/]", "", str(w)))
        if p:
            out.append((float(a) - ini, float(b) - ini, p))
    return out


_PALAVRAS_NUMERO = {"dois", "duas", "tres", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez", "onze", "doze",
                    "treze", "quatorze", "catorze", "quinze", "dezesseis", "dezessete", "dezoito", "dezenove", "vinte",
                    "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa", "cem", "cento",
                    "duzentos", "duzentas", "trezentos", "quatrocentos", "quinhentos", "seiscentos", "setecentos",
                    "oitocentos", "novecentos", "mil", "milhao", "milhoes", "bilhao", "bilhoes", "trilhao", "trilhoes"}


def tempo_da_fala(palavras: list, chaves: Sequence[str], desde: float) -> float | None:
    """Quando a fala diz uma das palavras (a partir de `desde`)."""
    if not chaves:
        return None
    for ini, _fim, p in palavras:
        if ini < desde:
            continue
        for ch in chaves:
            if ch == "#num":
                if re.search(r"\d", p) or p in _PALAVRAS_NUMERO:      # 3.3: a fala vem por extenso
                    return ini
            elif len(ch) >= 3 and (p.startswith(ch) or (len(p) >= 4 and ch.startswith(p[:6]))):
                return ini
    return None


def agendar(plano: PlanoMapa, palavras: list, dur: float, t_min: float) -> None:
    els = plano.elementos
    if not els:
        return
    achados: list[float | None] = []
    ult = max(0.0, t_min - 0.6)
    for el in els:
        tq = tempo_da_fala(palavras, el.chaves_lugar, ult) if el.chaves_lugar else None
        if tq is None:
            tq = tempo_da_fala(palavras, el.chaves, ult)
        achados.append(tq)
        if tq is not None:
            ult = tq + 0.05
    fim = max(t_min + 0.6, dur - 0.8)
    t_ant = t_min - 0.35
    for i, el in enumerate(els):
        if achados[i] is not None:
            el.t0 = max(t_ant + 0.28, achados[i] - 0.12, t_min)
        else:
            j = next((k for k in range(i + 1, len(els)) if achados[k] is not None), None)
            teto = (achados[j] - 0.35) if j is not None else fim
            faltam = ((j if j is not None else len(els)) - i) + (1 if j is not None else 0)
            passo = _lim((teto - max(t_ant, t_min - 0.3)) / max(1, faltam), 0.3, 0.9)
            el.t0 = max(t_min, t_ant + passo)
        el.t0 = min(el.t0, max(t_min, dur - 0.55))
        t_ant = el.t0
        tq = tempo_da_fala(palavras, el.acao_chaves, el.t0 - 0.2) if el.acao_chaves else None
        padrao = {"cair": 0.6, "explodir": 0.75, "sumir": 0.85, "subir": 0.6, "parar": 0.6}.get(el.acao, 0.45)
        el.tm = max(el.t0 + 0.35, (tq - 0.05) if tq is not None else el.t0 + padrao)
        el.tm = min(el.tm, max(el.t0 + 0.2, dur - 0.3))
        if el.tipo == "rota":
            el.dur = max(0.8, min(2.4, dur - el.t0 - 0.35))


def _alvos(plano: PlanoMapa) -> list[tuple[float, float, float]]:
    """Para onde o globo vira, e quando."""
    out: list[tuple[float, float, float]] = []
    for el in plano.elementos:
        lgs = [lg for lg in el.lugares if lg.tipo not in ("m", "l")]
        if not lgs:
            continue
        if el.tipo == "rota" and len(lgs) >= 2:
            us = _caminho(lgs, 40)
            for k in range(5):
                f = k / 4
                la, lo = us[min(len(us) - 1, int(f * (len(us) - 1)))]
                out.append((el.t0 + el.dur * f, la, lo))
        else:
            lg = lgs[0]
            la = lg.lat if lg.tipo == "g" else max(-55.0, min(60.0, lg.lat))
            out.append((el.t0, la, lg.lon))
    if not out:
        f = next((lg for lg in plano.foco if lg.tipo not in ("m",)), None)
        if f is not None:
            out.append((0.6, f.lat if f.tipo == "g" else max(-55.0, min(60.0, f.lat)), f.lon))
    out.sort(key=lambda x: x[0])
    limpo: list[tuple[float, float, float]] = []
    for a in out:                                   # alvos muito perto (no tempo) do anterior: fica o último
        if limpo and a[0] - limpo[-1][0] < 0.25:
            limpo[-1] = a
        else:
            limpo.append(a)
    return limpo


def _caminho(lgs: list[Lugar], n: int) -> list[tuple[float, float]]:
    """O caminho mais curto pela Terra (arco de círculo máximo) passando pelos lugares: [(lat, lon)]."""
    out: list[tuple[float, float]] = []
    for a, b in zip(lgs, lgs[1:]):
        ua, ub = _unit(a.lat, a.lon), _unit(b.lat, b.lon)
        dot = max(-1.0, min(1.0, sum(x * y for x, y in zip(ua, ub))))
        om = math.acos(dot)
        m = max(8, int(n * om / math.pi) + 8)
        for k in range(m + 1):
            f = k / m
            if om < 1e-6:
                u = ua
            else:
                s1, s2 = math.sin((1 - f) * om) / math.sin(om), math.sin(f * om) / math.sin(om)
                u = tuple(s1 * x + s2 * y for x, y in zip(ua, ub))
            la = math.degrees(math.asin(max(-1.0, min(1.0, u[2]))))
            lo = math.degrees(math.atan2(u[1], u[0]))
            if out and k == 0:
                continue
            out.append((la, lo))
    return out


# ====================================================================== desenhando as coisas no mapa
FICAM_NO_CHAO = {"vulcao", "montanha", "arvore", "flor", "casa", "predio", "pessoa", "dinossauro", "cachorro",
                 "fogo", "termometro", "gelo", "trofeu", "foguete", "carro", "navio", "onda", "terremoto", "tornado"}
COR_PINO = (232, 64, 72)


@dataclass
class _Part:
    x: float
    y: float
    vx: float
    vy: float
    r: float
    cor: tuple
    t0: float
    vida: float
    g: float = 300.0


class Desenho:
    def __init__(self, plano: PlanoMapa, cam: Any, ctx: Any, dur: float, semente: int, nomes: bool = True):
        self.plano, self.cam, self.ctx, self.dur = plano, cam, ctx, dur
        self.globo = isinstance(cam, Globo)
        self.nomes = nomes
        self.rnd = random.Random(semente * 5 + 1)
        self.parts: list[_Part] = []
        self.feitos: set = set()
        self.pos_rotulo: dict[int, tuple[float, float]] = {}
        self.ret_rotulos: list[tuple[float, float, float, float]] = []
        self.tam_ic = 132 if self.globo else 150
        self.impactos = [el.tm for el in plano.elementos if el.tipo == "icone" and el.acao in ("cair", "explodir")]
        self.aneis_regiao: dict[int, list] = {}
        lista = getattr(cam, "lista", [])
        for i, el in enumerate(plano.elementos):
            if el.tipo == "regiao" and el.lugares:
                self.aneis_regiao[i] = self._aneis_de(el.lugares[0], lista)
        for el in plano.elementos:                     # o lugar dos desenhos fica reservado (os nomes desviam)
            if el.tipo not in ("icone", "pino") or not el.lugares:
                continue
            t_ref = el.t0 + 0.3 if self.globo else max(el.t0 + 0.3, getattr(cam, "t_z1", 0.0))
            try:
                x, y, a = (W / 2, (VIEW[1] + VIEW[3]) / 2 - 40, 1.0) if el.lugares[0].tipo == "m" else \
                    cam.tela(el.lugares[0].lat, el.lugares[0].lon, t_ref)
            except Exception:  # noqa: BLE001
                continue
            if a < 0.3:
                continue
            if el.tipo == "icone":
                lado = self.tam_ic * (1.4 if el.qtd > 1 else 0.5)
                self.ret_rotulos.append((x - lado, y - self.tam_ic * 1.15, x + lado, y + 12))
            else:
                self.ret_rotulos.append((x - 32, y - 100, x + 32, y + 10))
        self._rotulos_prontos = False
        # onde já tem coisa (para o texto ir mais para cima)
        self.ocupado: dict[tuple, int] = {}
        for el in plano.elementos:
            if el.tipo in ("icone", "pino") and el.lugares:
                k = (round(el.lugares[0].lat, 2), round(el.lugares[0].lon, 2))
                self.ocupado[k] = max(self.ocupado.get(k, 0), 2 if el.tipo == "icone" else 1)
            elif el.tipo == "rota" and len(el.lugares) >= 2:
                for lg in (el.lugares[0], el.lugares[-1]):
                    k = (round(lg.lat, 2), round(lg.lon, 2))
                    alto = 2 if (lg is el.lugares[-1] and el.icone and el.icone != "onda") else 1
                    self.ocupado[k] = max(self.ocupado.get(k, 0), alto)

    # ---- os contornos de um lugar (para pintar)
    def _aneis_de(self, lg: Lugar, lista: list[Pais]) -> list:
        if lg.tipo == "e" and lg.uf:
            return list(estados_br(self.ctx).get(lg.uf, []))
        if lg.tipo == "p" and lg.pais:
            return [a for p in lista if p.nome == lg.pais for a in p.aneis]
        if lg.tipo == "k" and lg.caixa:
            a0, a1, b0, b1 = lg.caixa
            meio = (a0 + a1) / 2
            out = []
            for p in lista:
                la, lo = p.centro
                while lo - meio > 180:
                    lo -= 360
                while lo - meio < -180:
                    lo += 360
                if a0 <= lo <= a1 and b0 <= la <= b1 and p.nome not in ("Antarctica",):
                    out.extend(p.aneis)
            return out
        return []

    def _paises_regiao(self, lg: Lugar, lista: list[Pais]) -> list[str]:
        if lg.tipo == "p" and lg.pais:
            return [lg.pais]
        if lg.tipo == "k" and lg.caixa:
            a0, a1, b0, b1 = lg.caixa
            meio = (a0 + a1) / 2
            out = []
            for p in lista:
                la, lo = p.centro
                while lo - meio > 180:
                    lo -= 360
                while lo - meio < -180:
                    lo += 360
                if a0 <= lo <= a1 and b0 <= la <= b1 and p.nome != "Antarctica":
                    out.append(p.nome)
            return out
        return []

    def _t_ref(self, t0: float) -> float:
        return t0 + 0.3 if self.globo else max(t0 + 0.3, getattr(self.cam, "t_z1", 0.0) + 0.05)

    def _planejar_rotulos(self) -> None:
        """Onde vai cada nome e cada texto (decidido uma vez, com a câmera no lugar final, sem um cobrir o outro)."""
        self._rotulos_prontos = True
        prio = {"icone": 0, "pino": 0, "rota": 0, "circulo": 1, "regiao": 2, "texto": 3}
        for i, el in sorted(enumerate(self.plano.elementos), key=lambda x: (prio.get(x[1].tipo, 2), x[1].t0)):
            if not el.lugares:
                continue
            tr = self._t_ref(el.t0)
            if el.tipo == "texto":
                x, y, _a = self._ponto(el.lugares[0], tr)
                numero = bool(re.search(r"\d", el.texto))
                et = etiqueta(el.texto, 54 if numero else 46, self.ctx, AMARELO if numero else (255, 255, 255))
                k = (round(el.lugares[0].lat, 2), round(el.lugares[0].lon, 2))
                alto = self.ocupado.get(k, 0)
                tw, th, ti = et.width, et.height, self.tam_ic
                if el.lugares[0].tipo == "m":
                    cands = [(0, -330), (0, -460), (0, 230)]
                elif alto == 2:
                    cands = [(0, -ti * 1.35), (tw / 2 + ti * 0.5, -ti * 0.62), (-tw / 2 - ti * 0.5, -ti * 0.62),
                             (0, -ti * 1.35 - th - 12), (0, 118)]
                elif alto == 1:
                    cands = [(0, -170), (tw / 2 + 48, -64), (-tw / 2 - 48, -64), (0, -240), (0, 70)]
                else:
                    cands = [(0, -70), (tw / 2 + 30, 0), (-tw / 2 - 30, 0), (0, 70), (0, -140)]
                escolha, r = cands[0], None
                for ox, oy in cands:
                    ex = max(tw / 2 + 16, min(W - tw / 2 - 16, x + ox))
                    ey = max(th / 2 + 160, y + oy)
                    rr = (ex - tw / 2, ey - th / 2, ex + tw / 2, ey + th / 2)
                    if r is None:
                        r = rr
                    if not any(not (rr[2] < q[0] or rr[0] > q[2] or rr[3] < q[1] or rr[1] > q[3])
                               for q in self.ret_rotulos):
                        escolha, r = (ox, oy), rr
                        break
                self.pos_rotulo[i] = escolha
                if r is not None:
                    self.ret_rotulos.append(r)
                continue
            if not (self.nomes and el.rotulo):
                continue
            lg = el.lugares[0]
            if el.mostra_rotulo:
                if el.tipo == "regiao" and lg.tipo in ("p", "e", "k"):
                    x, y, a = self._centro_regiao(i, el, tr)
                else:
                    x, y, a = self._ponto(lg, tr)
                nome = el.lugares[0].nome if el.tipo == "rota" else el.rotulo
                et = etiqueta(nome, 34 if lg.tipo not in ("p", "k", "o") else 40, self.ctx)
                self.pos_rotulo[i] = self._lugar_rotulo(el, x, y, et)
            if el.tipo == "rota" and el.rotulo_fim and len(el.lugares) >= 2:
                lf = el.lugares[-1]
                xf, yf, _af = self._ponto(lf, self._t_ref(el.t0 + el.dur))
                et2 = etiqueta(lf.nome, 34 if lf.tipo not in ("p",) else 40, self.ctx)
                self.pos_rotulo[("fim", i)] = self._lugar_rotulo(el, xf, yf, et2, fim=True)   # type: ignore[index]

    # ---- o quadro
    def quadro(self, t: float) -> Image.Image:
        if not self._rotulos_prontos:
            self._planejar_rotulos()
        cam = self.cam
        dx = dy = 0.0
        for tm in self.impactos:                      # o chão treme na batida
            if 0 <= t - tm < 0.45:
                a = 16 * (1 - (t - tm) / 0.45)
                dx += a * math.sin(t * 71)
                dy += a * 0.7 * math.cos(t * 53)
        cam.tremor = (dx, dy)
        if self.globo:
            im = cam.base(t, self._cores_globo(t))
        else:
            im = cam.base(t)
        d = ImageDraw.Draw(im, "RGBA")
        els = list(enumerate(self.plano.elementos))
        for i, el in els:
            if el.tipo == "regiao" and t >= el.t0:
                self._regiao(im, i, el, t)
        for i, el in els:
            if (el.tipo == "linha" or (el.lugares and el.lugares[0].tipo == "l")) and t >= el.t0:
                self._linha(d, el, t)
        for i, el in els:
            if el.tipo == "circulo" and t >= el.t0:
                self._circulo(im, el, t)
        for i, el in els:
            if el.tipo == "rota" and t >= el.t0 - 0.05:
                self._rota(im, i, el, t)
        marcas = []
        for i, el in els:
            if el.tipo in ("icone", "pino") and t >= el.t0 - 0.02 and el.lugares:
                x, y, a = self._ponto(el.lugares[0], t)
                marcas.append((y, i, el, x, a))
        for _y, i, el, x, a in sorted(marcas, key=lambda m: m[0]):
            if el.tipo == "pino":
                self._pino(im, el, x, _y, a, t)
            else:
                self._icone(im, i, el, x, _y, a, t)
        self._particulas(im, t)
        for i, el in els:                             # os nomes e os textos por cima de tudo
            if t >= el.t0 + 0.1 and (el.mostra_rotulo or (el.tipo == "rota" and el.rotulo_fim)) and self.nomes \
                    and el.rotulo and el.lugares:
                self._rotulo(im, i, el, t)
        for i, el in els:
            if el.tipo == "texto" and t >= el.t0:
                self._texto(im, i, el, t)
        if not self.globo:
            self._enfeites(im, t)
        return im

    def _ponto(self, lg: Lugar, t: float) -> tuple[float, float, float]:
        if lg.tipo == "m":
            return W / 2, (VIEW[1] + VIEW[3]) / 2 - 40, 1.0
        return self.cam.tela(lg.lat, lg.lon, t)

    # ---- pintar um lugar
    def _cores_globo(self, t: float) -> dict:
        cores: dict[str, tuple] = {}
        lista = getattr(self.cam, "lista", [])
        for el in self.plano.elementos:
            if el.tipo != "regiao" or t < el.t0 or not el.lugares:
                continue
            k = _ease((t - el.t0) / (1.1 if el.efeito == "cobrir" else 0.4))
            for nome in self._paises_regiao(el.lugares[0], lista):
                base = next((p.cor for p in lista if p.nome == nome), (140, 200, 110))
                if el.efeito == "cobrir":
                    cores[nome] = _mix(base, el.cor, 0.85 * k)
                else:
                    pul = 0.65 + 0.2 * math.sin((t - el.t0) * 5)
                    cores[nome] = _mix(base, AMARELO, pul * k)
        return cores

    def _regiao(self, im: Image.Image, i: int, el: Elemento, t: float) -> None:
        lg = el.lugares[0] if el.lugares else None
        if lg is None or lg.tipo in ("l", "m"):
            return
        idade = t - el.t0
        aneis = self.aneis_regiao.get(i) or []
        if not aneis or lg.tipo in ("o", "r", "g", "c"):
            self._mancha(im, lg, el, t)
            return
        if lg.tipo == "e" and self.globo:
            pass
        elif self.globo:                              # o país já foi pintado no desenho do globo
            if lg.tipo != "k":
                self._contorno_regiao(im, aneis, el, t)
            return
        cor = el.cor if el.efeito == "cobrir" else AMARELO
        if not self.globo:
            mk, borda, _preta = self._mascaras(i, aneis)
            mk = self.cam.transformar(mk, 2, t)
        else:
            mk = Image.new("L", (W, H), 0)
            dm = ImageDraw.Draw(mk)
            for a in aneis:
                pts = self.cam.anel_tela(a, t)
                if len(pts) >= 3:
                    dm.polygon(pts, fill=255)
            borda = None
        if el.efeito == "cobrir":                     # vai cobrindo a partir do lugar
            x, y, _a = self._ponto(lg, t)
            r = 2200 * _ease(idade / 1.4)
            circ = Image.new("L", (W, H), 0)
            ImageDraw.Draw(circ).ellipse([x - r, y - r, x + r, y + r], fill=255)
            mk = ImageChops.multiply(mk, circ)
            forca = 0.78
        else:
            forca = (0.72 + 0.1 * math.sin(idade * 5)) * _ease(idade / 0.35)
        im.paste(Image.new("RGB", (W, H), cor), (0, 0), mk.point(lambda v: int(v * forca)))
        if el.efeito == "cobrir" and el.cor == COR_MATERIAL.get("gota"):
            d = ImageDraw.Draw(im, "RGBA")           # marolinhas na água que cobriu
            x, y, _a = self._ponto(lg, t)
            for k in range(6):
                ang = k * 1.05
                rr = 40 + 90 * ((idade * 0.6 + k * 0.17) % 1.0)
                d.arc([x + 60 * math.cos(ang) - rr * 0.5, y + 40 * math.sin(ang) - rr * 0.3,
                       x + 60 * math.cos(ang) + rr * 0.5, y + 40 * math.sin(ang) + rr * 0.3], 200, 340,
                      fill=(255, 255, 255, 120), width=4)
        if borda is not None:                         # o contorno (feito uma vez, no mapa parado)
            bt = self.cam.transformar(borda, 2, t)
            a = _ease(idade / 0.3) * ((0.75 + 0.25 * math.sin(idade * 6)) if el.efeito != "cobrir" else 0.9)
            cor_b = (255, 255, 255) if el.efeito == "cobrir" else (255, 244, 170)
            preto = self.cam.transformar(self._mascaras(i, aneis)[2], 2, t)
            im.paste(TINTA, (0, 0), preto.point(lambda v: int(v * a)))
            im.paste(cor_b, (0, 0), bt.point(lambda v: int(v * a)))
        else:
            self._contorno_regiao(im, aneis, el, t)

    def _mascaras(self, i: int, aneis: list) -> tuple[Image.Image, Image.Image, Image.Image]:
        chave = ("masc", i)
        if chave not in self.pos_rotulo:
            cam = self.cam
            w, h = max(1, cam.mw // 2), max(1, cam.mh // 2)
            fill, borda, preta = Image.new("L", (w, h), 0), Image.new("L", (w, h), 0), Image.new("L", (w, h), 0)
            df, db, dp = ImageDraw.Draw(fill), ImageDraw.Draw(borda), ImageDraw.Draw(preta)
            larg = 3 if len(aneis) > 6 else 5
            for a in aneis:
                pts = [(x / 2, y / 2) for x, y in (cam._proj_cru(lo, la) for lo, la in _anel_perto(a, cam.lon_c))]
                if len(pts) >= 3:
                    df.polygon(pts, fill=255)
                    db.line(pts + [pts[0]], fill=255, width=larg)
                    dp.line(pts + [pts[0]], fill=255, width=larg + 4)
            self.pos_rotulo[chave] = (fill, borda, preta)     # type: ignore[index]
        return self.pos_rotulo[chave]                         # type: ignore[index,return-value]

    def _contorno_regiao(self, im: Image.Image, aneis: list, el: Elemento, t: float) -> None:
        idade = t - el.t0
        d = ImageDraw.Draw(im, "RGBA")
        a = int(255 * _ease(idade / 0.3))
        larg = 7 + int(3 * (0.5 + 0.5 * math.sin(idade * 6)))
        cor = (255, 255, 255) if el.efeito == "cobrir" else (255, 244, 170)
        for an in aneis:
            pts = self.cam.anel_tela(an, t)
            if len(pts) < 3:
                continue
            bx0, bx1, by0, by1 = _caixa_pts(pts)
            if bx1 < -50 or bx0 > W + 50 or by1 < -50 or by0 > H + 50 or (bx1 - bx0) + (by1 - by0) < 6:
                continue
            d.line(pts + [pts[0]], fill=TINTA + (a,), width=larg + 6, joint="curve")
            d.line(pts + [pts[0]], fill=cor + (a,), width=larg, joint="curve")

    def _mancha(self, im: Image.Image, lg: Lugar, el: Elemento, t: float) -> None:
        """Lugar sem contorno (oceano, região, polo, cidade): uma mancha brilhando em volta."""
        idade = t - el.t0
        x, y, a = self._ponto(lg, t)
        if a <= 0.05:
            return
        if lg.caixa:
            graus = (lg.caixa[1] - lg.caixa[0]) * 0.22
        else:
            graus = (lg.abertura or 8.0) * 0.45 if lg.tipo != "g" else 14.0
        r = max(70.0, min(420.0, graus * 111.32 * self.cam.px_por_km(lg.lat, t)))
        r *= _back(idade / 0.5)
        cor = el.cor if el.efeito == "cobrir" else AMARELO
        cam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dc = ImageDraw.Draw(cam)
        dc.ellipse([x - r, y - r * 0.8, x + r, y + r * 0.8], fill=cor + (int(120 * a),))
        cam = cam.filter(ImageFilter.GaussianBlur(6))
        im.paste(cam, (0, 0), cam)
        d = ImageDraw.Draw(im, "RGBA")
        n = 28
        for k in range(n):                             # contorno tracejado girando devagar
            if k % 2:
                continue
            a0 = 360 * k / n + idade * 12
            d.arc([x - r, y - r * 0.8, x + r, y + r * 0.8], a0, a0 + 360 / n * 0.9,
                  fill=(255, 255, 255, int(220 * a)), width=7)

    def _linha(self, d: ImageDraw.ImageDraw, el: Elemento, t: float) -> None:
        lg = el.lugares[0]
        idade = t - el.t0
        k = _ease(idade / 0.9)
        pts = []
        if lg.linha == "lon":
            for la in range(-85, 86, 3):
                pts.append(self.cam.tela(la, lg.lon, t))
        else:
            base = getattr(self.cam, "lon_c", None)
            lon0 = (base if base is not None else self.cam.vista(t)[1]) - 179
            for k2 in range(0, 359, 3):
                pts.append(self.cam.tela(lg.lat, lon0 + k2, t))
        vis = [(x, y) for x, y, a in pts if a > 0.3]
        if len(vis) < 2:
            return
        ate = max(2, int(len(vis) * k))
        for j in range(0, ate - 1, 2):
            d.line([vis[j], vis[j + 1]], fill=TINTA + (230,), width=12)
            d.line([vis[j], vis[j + 1]], fill=(255, 90, 90, 255), width=6)

    def _circulo(self, im: Image.Image, el: Elemento, t: float) -> None:
        lg = el.lugares[0]
        idade = t - el.t0
        x, y, a = self._ponto(lg, t)
        if a <= 0.05:
            return
        r = el.raio_km * self.cam.px_por_km(lg.lat, t) * _ease(idade / 0.7)
        r = max(48.0 * _ease(idade / 0.7), min(1400.0, r))
        cam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dc = ImageDraw.Draw(cam)
        dc.ellipse([x - r, y - r, x + r, y + r], fill=(255, 90, 60, int(85 * a)))
        im.paste(cam, (0, 0), cam)
        d = ImageDraw.Draw(im, "RGBA")
        n = max(16, int(r / 9))
        for k in range(0, n, 2):
            a0 = 360 * k / n
            d.arc([x - r - 3, y - r - 3, x + r + 3, y + r + 3], a0, a0 + 360 / n, fill=TINTA + (int(230 * a),), width=11)
            d.arc([x - r, y - r, x + r, y + r], a0, a0 + 360 / n, fill=(255, 255, 255, int(255 * a)), width=5)
        if el.texto and idade > 0.4:
            et = etiqueta(el.texto, 40, self.ctx, (255, 120, 90), (255, 255, 255))
            ex, ey = x + r * 0.71 + et.width * 0.3, y - r * 0.71 - et.height * 0.2
            ex = max(et.width / 2 + 20, min(W - et.width / 2 - 20, ex))
            ey = max(et.height / 2 + 150, min(VIEW[3], ey))
            _colar(im, et, ex, ey, _back((idade - 0.4) / 0.35))

    def _rota(self, im: Image.Image, i: int, el: Elemento, t: float) -> None:
        lgs = [lg for lg in el.lugares if lg.tipo not in ("m", "l")]
        if len(lgs) < 2:
            return
        chave = ("caminho", i)
        if chave not in self.pos_rotulo:
            self.pos_rotulo[chave] = _caminho(lgs, 48)   # type: ignore[index]
        cam_pts = self.pos_rotulo[chave]                  # type: ignore[index]
        tela = [self.cam.tela(la, lo, t) for la, lo in cam_pts]
        p = _ease_io((t - el.t0) / max(0.3, el.dur))
        ate = max(1, int(round((len(tela) - 1) * p)))
        d = ImageDraw.Draw(im, "RGBA")
        x0, y0, a0 = tela[0]
        self._pino_pequeno(im, x0, y0, a0, t - el.t0)
        if el.icone == "onda":                            # a onda se espalhando a partir de onde começou
            hx, hy, _ha = tela[ate]
            dist = math.hypot(hx - x0, hy - y0)
            for k, fr in enumerate((1.0, 0.78, 0.56, 0.34)):
                rr = dist * fr
                if rr > 12:
                    al = int(150 * (1 - k * 0.2) * a0 * max(0.2, 1 - rr / 1100))
                    d.ellipse([x0 - rr, y0 - rr * 0.92, x0 + rr, y0 + rr * 0.92], outline=TINTA + (al,), width=10)
                    d.ellipse([x0 - rr, y0 - rr * 0.92, x0 + rr, y0 + rr * 0.92],
                              outline=(150, 220, 255, al), width=5)
        seg_vis = []
        for j in range(ate):
            xa, ya, aa = tela[j]
            xb, yb, ab = tela[j + 1]
            if aa > 0.3 and ab > 0.3 and math.hypot(xb - xa, yb - ya) < 400:
                seg_vis.append(((xa, ya), (xb, yb), j))
        for (pa, pb, j) in seg_vis:
            d.line([pa, pb], fill=TINTA + (235,), width=13)
        for (pa, pb, j) in seg_vis:
            if j % 2 == 0:
                d.line([pa, pb], fill=(255, 255, 255, 255), width=7)
        hx, hy, ha = tela[ate]
        if p < 1 and ha > 0.2 and el.icone:
            jx, jy, _ = tela[max(0, ate - 2)]
            ang = math.degrees(math.atan2(hy - jy, hx - jx)) if (hx, hy) != (jx, jy) else 0.0
            spr = _icone(el.icone, int(self.tam_ic * 0.86), int(t * 10))
            giro, espelho = 0.0, False
            if el.icone in GIRAM_NA_ROTA:
                base = {"aviao": 0.0, "passaro": 0.0, "foguete": -90.0, "meteoro": 45.0, "ovni": None}.get(el.icone, 0.0)
                giro = 0.0 if base is None else -(ang - base)
            elif hx < jx:
                espelho = True
            if espelho:
                spr = spr.transpose(Image.FLIP_LEFT_RIGHT)
            for k in range(1, 6):                          # rastro
                jj = max(0, ate - k * 2)
                tx, ty, ta = tela[jj]
                rr = 11 - k * 1.6
                d.ellipse([tx - rr, ty - rr, tx + rr, ty + rr], fill=(255, 255, 255, int(160 * (1 - k / 6) * ta)))
            _colar(im, spr, hx, hy, 1.0, giro, ha)
        elif p < 1 and ha > 0.2:
            d.ellipse([hx - 15, hy - 15, hx + 15, hy + 15], fill=TINTA + (255,))
            d.ellipse([hx - 10, hy - 10, hx + 10, hy + 10], fill=COR_PINO + (255,))
        if p >= 1:
            xf, yf, af = tela[-1]
            chegou = t - (el.t0 + el.dur)
            if chave + ("ok",) not in self.feitos:        # type: ignore[operator]
                self.feitos.add(chave + ("ok",))          # type: ignore[operator]
                self._puff(xf, yf, t, [(255, 255, 255), AMARELO, (150, 220, 255)], 16, 240)
            self._pino_grande(im, xf, yf, af, chegou)
            if el.icone and el.icone != "onda":
                _colar(im, _icone(el.icone, int(self.tam_ic * 0.8), int(t * 10)), xf, yf - self.tam_ic * 0.95,
                       _back(chegou / 0.35), 0.0, af)
            if el.texto and chegou > 0.15:
                et = etiqueta(el.texto, 46, self.ctx, AMARELO)
                _colar(im, et, max(et.width / 2 + 20, min(W - et.width / 2 - 20, xf)),
                       max(200, yf - self.tam_ic * 1.7), _back((chegou - 0.15) / 0.35), 0.0, af)

    def _pino_pequeno(self, im: Image.Image, x: float, y: float, a: float, idade: float) -> None:
        if a <= 0.1 or idade < 0:
            return
        d = ImageDraw.Draw(im, "RGBA")
        r = 13 * _back(idade / 0.3)
        d.ellipse([x - r - 5, y - r - 5, x + r + 5, y + r + 5], fill=TINTA + (int(255 * a),))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, int(255 * a)))
        d.ellipse([x - r * 0.5, y - r * 0.5, x + r * 0.5, y + r * 0.5], fill=COR_PINO + (int(255 * a),))

    def _pino_grande(self, im: Image.Image, x: float, y: float, a: float, idade: float) -> None:
        if a <= 0.05 or idade < -0.02:
            return
        d = ImageDraw.Draw(im, "RGBA")
        for atraso in (0.0, 0.6):                          # ondas saindo do lugar
            f = ((idade - atraso) % 1.2) / 1.2 if idade > atraso else None
            if f is not None:
                ra = 14 + 70 * f
                d.ellipse([x - ra, y - ra * 0.55, x + ra, y + ra * 0.55], outline=COR_PINO + (int(220 * (1 - f) * a),),
                          width=5)
        d.ellipse([x - 22, y - 8, x + 22, y + 8], fill=(20, 10, 40, int(90 * a)))
        spr = _pino_img(92, COR_PINO)
        cai = 1 - _quique(idade / 0.55)
        _colar(im, spr, x, y - spr.height / 2 + 6 - 150 * cai, 1.0, 0.0, a * _lim(idade / 0.08))

    def _pino(self, im: Image.Image, el: Elemento, x: float, y: float, a: float, t: float) -> None:
        self._pino_grande(im, x, y, a, t - el.t0)

    # ---- um desenho no lugar
    def _icone(self, im: Image.Image, i: int, el: Elemento, x: float, y: float, a: float, t: float) -> None:
        if a <= 0.05:
            return
        idade = t - el.t0
        tam = self.tam_ic
        ac = el.acao
        d = ImageDraw.Draw(im, "RGBA")
        chao = el.icone in FICAM_NO_CHAO
        if ac not in ("cair",):                           # a marca do lugar
            r = 10 * _back(idade / 0.3)
            d.ellipse([x - r - 5, y - r * 0.6 - 4, x + r + 5, y + r * 0.6 + 4], fill=TINTA + (int(230 * a),))
            d.ellipse([x - r, y - r * 0.6, x + r, y + r * 0.6], fill=(255, 255, 255, int(255 * a)))
        if el.qtd > 1:
            self._muitos(im, el, x, y, a, t)
            return
        cx, cy = x, (y - tam * 0.45 if chao else y - tam * 0.62)
        esc = _back(idade / 0.4)
        ang = 0.0
        alfa = a
        fase = int(t * 10) % 16
        if ac in ("entrar", "flutuar", "orbitar", "acender", "apagar"):
            cy += 5 * math.sin(idade * 2.4 + i)
        if not chao and ac not in ("cair",):              # a sombra de quem flutua
            d.ellipse([x - tam * 0.26, y - 7, x + tam * 0.26, y + 7], fill=(20, 10, 40, int(70 * a)))
        if ac == "cair":
            tm = el.tm
            if t < tm:
                f = _lim(idade / max(0.15, tm - el.t0))
                f = f * f
                sx, sy = x - 330, y - 760
                cx, cy = sx + (x - sx) * f, sy + (y - sy) * f
                esc = 1.0
                for k in range(1, 5):                     # linhas de velocidade
                    dxl, dyl = (x - sx), (y - sy)
                    n_ = math.hypot(dxl, dyl) or 1
                    ux, uy = dxl / n_, dyl / n_
                    ox, oy = -uy * (k - 2.5) * 22, ux * (k - 2.5) * 22
                    d.line([(cx - ux * tam * 0.5 + ox, cy - uy * tam * 0.5 + oy),
                            (cx - ux * tam * (1.1 + 0.15 * k) + ox, cy - uy * tam * (1.1 + 0.15 * k) + oy)],
                           fill=(255, 255, 255, 190), width=6)
            else:
                self._impacto(im, i, x, y, t, tm, el.icone == "meteoro")
                if el.icone == "meteoro":
                    return
                cy = y - tam * 0.45
                esc = 1.0 + 0.25 * math.sin(min(1.0, (t - tm) / 0.25) * math.pi) * (1 - min(1.0, (t - tm) / 0.25))
        elif ac == "explodir":
            if t < el.tm:
                cx += 7 * math.sin(t * 70) * _lim(idade / max(0.2, el.tm - el.t0))
            else:
                self._impacto(im, i, x, cy, t, el.tm, True)
                return
        elif ac == "sumir" and t >= el.tm:
            f = (t - el.tm) / 0.35
            if ("sumiu", i) not in self.feitos:
                self.feitos.add(("sumiu", i))
                self._puff(cx, cy, t, [(255, 255, 255), (220, 220, 235)], 22, 240)
            if f >= 1:
                for k in range(0, 24, 2):
                    a0 = 15 * k
                    d.arc([cx - tam * 0.4, cy - tam * 0.4, cx + tam * 0.4, cy + tam * 0.4], a0, a0 + 9,
                          fill=(255, 255, 255, int(190 * a)), width=6)
                return
            esc *= 1 - _ease(f)
        elif ac == "girar":
            if el.icone in ("furacao", "tornado", "terra", "sol", "moeda", "neve"):
                fase = int(t * 16) % 16
                ang = -(idade * 160) % 360 if el.icone == "furacao" else 0.0
            else:
                ang = -(idade * 140) % 360
        elif ac == "pulsar":
            esc *= 1 + 0.1 * math.sin(idade * 7)
            for k in (0.0, 0.5):
                f = ((idade + k) % 1.0)
                rr = tam * (0.35 + 0.6 * f)
                d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(255, 255, 255, int(170 * (1 - f) * a)), width=5)
        elif ac == "tremer":
            cx += 8 * math.sin(t * 61 + i)
            cy += 5 * math.cos(t * 47 + i)
            self._rachaduras(d, x, y, idade, a)
        elif ac == "crescer":
            esc *= 1 + 0.6 * _ease((idade - 0.3) / max(0.6, self.dur - el.t0 - 0.5))
        elif ac == "encolher":
            esc *= 1 - 0.55 * _ease((idade - 0.3) / max(0.6, self.dur - el.t0 - 0.5))
        elif ac == "derreter":
            f = _ease((t - el.tm) / max(0.6, self.dur - el.tm - 0.3)) if t > el.tm else 0.0
            spr = _icone(el.icone, tam, fase)
            spr = spr.resize((max(1, int(tam * (1 + 0.35 * f))), max(1, int(tam * (1 - 0.55 * f)))), Image.BILINEAR)
            pr = tam * (0.3 + 0.55 * f)
            d.ellipse([x - pr, y - pr * 0.32, x + pr, y + pr * 0.32], fill=(110, 190, 255, int(200 * a)))
            d.ellipse([x - pr * 0.6, y - pr * 0.18, x + pr * 0.2, y], fill=(200, 236, 255, int(160 * a)))
            _colar(im, spr, x, y - spr.height / 2, esc, 0.0, a)
            return
        elif ac == "esquentar":
            k = _ease((t - el.tm) / 0.6) if t > el.tm else 0.0
            if k > 0:
                cam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                rr = tam * (1.15 + 0.1 * math.sin(idade * 5))
                ImageDraw.Draw(cam).ellipse([x - rr, y - rr * 0.8, x + rr, y + rr * 0.8], fill=(255, 80, 40, int(110 * k * a)))
                cam = cam.filter(ImageFilter.GaussianBlur(18))
                im.paste(cam, (0, 0), cam)
                for j, off in enumerate((-0.3, 0.0, 0.3)):  # ondas de calor
                    pts = [(cx + tam * off + 9 * math.sin(v / 8 * 9 - t * 8 + j), cy - tam * 0.55 - v / 8 * tam * 0.6)
                           for v in range(9)]
                    d.line(pts, fill=(255, 235, 200, int(170 * k)), width=5, joint="curve")
        elif ac == "congelar":
            k = _ease((t - el.tm) / 0.6) if t > el.tm else 0.0
            if k > 0:
                cam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                rr = tam * 1.15
                ImageDraw.Draw(cam).ellipse([x - rr, y - rr * 0.8, x + rr, y + rr * 0.8], fill=(170, 230, 255, int(120 * k * a)))
                cam = cam.filter(ImageFilter.GaussianBlur(16))
                im.paste(cam, (0, 0), cam)
                if self.rnd.random() < 0.5:
                    self.parts.append(_Part(x + self.rnd.uniform(-tam, tam), y - tam * 1.2, self.rnd.uniform(-20, 20),
                                            self.rnd.uniform(40, 90), self.rnd.uniform(4, 8), (240, 250, 255), t, 1.2, 30))
        elif ac == "subir" and t > el.tm:
            f = ((t - el.tm) / 1.2) ** 2
            cy -= 900 * f
            if self.rnd.random() < 0.7:
                self.parts.append(_Part(cx + self.rnd.uniform(-12, 12), cy + tam * 0.45, self.rnd.uniform(-30, 30),
                                        self.rnd.uniform(40, 110), self.rnd.uniform(9, 18), (236, 236, 242), t, 0.9, 0))
        elif ac == "voar":
            ang_v = idade * 2.2
            cx = x + 120 * math.cos(ang_v)
            cy = y - tam * 0.7 + 50 * math.sin(ang_v)
        elif ac == "parar" and t > el.tm:
            cx += 9 * math.sin(t * 60) * max(0.0, 1 - (t - el.tm) / 0.5)
        elif ac == "apagar" and t > el.tm:
            alfa = a * (1 - 0.55 * _ease((t - el.tm) / 0.6))
        if ac == "acender":
            pul = 0.6 + 0.4 * math.sin(idade * 5)
            cam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            rr = tam * 0.85
            ImageDraw.Draw(cam).ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(255, 236, 140, int(150 * pul * a)))
            cam = cam.filter(ImageFilter.GaussianBlur(20))
            im.paste(cam, (0, 0), cam)
        spr = _icone(el.icone, tam, fase)
        _colar(im, spr, cx, cy, esc, ang, alfa)

    def _muitos(self, im: Image.Image, el: Elemento, x: float, y: float, a: float, t: float) -> None:
        idade = t - el.t0
        n = min(9, max(3, el.qtd))
        tam = int(self.tam_ic * 0.6)
        for k in range(n):
            ang = -math.pi / 2 + k * 2.4
            rr = 0 if k == 0 else tam * (0.55 + 0.17 * k)
            px, py = x + rr * math.cos(ang), y - tam * 0.5 + rr * math.sin(ang) * 0.6
            e = _back((idade - 0.07 * k) / 0.3)
            if e > 0.02:
                spr = _icone(el.icone, tam, (int(t * 10) + k) % 16, k)
                _colar(im, spr, px, py + 4 * math.sin(t * 3 + k), e, 0.0, a)

    def _rachaduras(self, d: ImageDraw.ImageDraw, x: float, y: float, idade: float, a: float) -> None:
        rnd = random.Random(int(x) * 7 + int(y))
        k = _ease(idade / 0.8)
        for j in range(6):
            ang = j * math.pi / 3 + rnd.uniform(-0.3, 0.3)
            pts = [(x, y)]
            comp = 0.0
            while comp < 150 * k:
                comp += 26
                ang += rnd.uniform(-0.5, 0.5)
                pts.append((pts[-1][0] + 26 * math.cos(ang), pts[-1][1] + 26 * math.sin(ang) * 0.6))
            if len(pts) > 1:
                d.line(pts, fill=TINTA + (int(230 * a),), width=7, joint="curve")
        for f0 in (0.0, 0.5):
            f = ((idade + f0) % 1.0)
            rr = 30 + 150 * f
            d.ellipse([x - rr, y - rr * 0.55, x + rr, y + rr * 0.55], outline=(255, 255, 255, int(150 * (1 - f) * a)),
                      width=4)

    def _impacto(self, im: Image.Image, i: int, x: float, y: float, t: float, tm: float, cratera: bool) -> None:
        idade = t - tm
        d = ImageDraw.Draw(im, "RGBA")
        if ("bum", i) not in self.feitos:
            self.feitos.add(("bum", i))
            self._puff(x, y, t, [(255, 210, 60), (255, 130, 40), (255, 250, 200), (130, 110, 110)], 36, 520)
        if cratera:                                       # a cratera fica
            d.ellipse([x - 62, y - 26, x + 62, y + 26], fill=TINTA + (230,))
            d.ellipse([x - 52, y - 20, x + 52, y + 18], fill=(92, 62, 50, 255))
            d.ellipse([x - 40, y - 12, x + 30, y + 10], fill=(60, 40, 34, 255))
        for k, atraso in enumerate((0.0, 0.12, 0.24)):     # ondas de choque
            f = (idade - atraso) / 0.9
            if 0 <= f <= 1:
                rr = 40 + 340 * _ease(f)
                d.ellipse([x - rr, y - rr * 0.62, x + rr, y + rr * 0.62],
                          outline=(255, 236, 200, int(230 * (1 - f))), width=max(3, int(12 * (1 - f))))
        if idade < 0.35:
            p = idade / 0.35
            _colar(im, _icone("explosao", int(self.tam_ic * (0.9 + 1.3 * p)), int(t * 20)), x, y - 30, 1.0, 0.0,
                   1 - p * 0.9)
            if idade < 0.08:
                cam = Image.new("RGBA", (W, H), (255, 255, 255, int(120 * (1 - idade / 0.08))))
                im.paste(cam, (0, 0), cam)

    def _puff(self, x: float, y: float, t: float, cores: list, n: int, forca: float) -> None:
        for _ in range(n):
            a = self.rnd.uniform(0, 2 * math.pi)
            v = self.rnd.uniform(0.35, 1.0) * forca
            self.parts.append(_Part(x, y, v * math.cos(a), v * math.sin(a) * 0.75 - 60, self.rnd.uniform(6, 15),
                                    self.rnd.choice(cores), t, self.rnd.uniform(0.45, 0.9)))

    def _particulas(self, im: Image.Image, t: float) -> None:
        if not self.parts:
            return
        d = ImageDraw.Draw(im, "RGBA")
        vivas = []
        for p in self.parts:
            idade = t - p.t0
            if idade > p.vida:
                continue
            vivas.append(p)
            if idade < 0:
                continue
            x = p.x + p.vx * idade
            y = p.y + p.vy * idade + p.g * idade * idade
            r = p.r * (1 - 0.5 * idade / p.vida)
            al = int(235 * (1 - idade / p.vida))
            d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(p.cor[:3]) + (max(0, al),))
        self.parts = vivas

    # ---- nomes, textos e enfeites
    def _rotulo(self, im: Image.Image, i: int, el: Elemento, t: float) -> None:
        lg = el.lugares[0]
        if el.tipo == "regiao" and lg.tipo in ("p", "e", "k") and lg.pais != "" or lg.tipo == "k":
            x, y, a = self._centro_regiao(i, el, t)
        else:
            x, y, a = self._ponto(lg, t)
        if a <= 0.2:
            return
        idade = t - el.t0 - 0.1
        nome = el.rotulo
        if el.tipo == "rota" and len(el.lugares) >= 2:
            nome = el.lugares[0].nome
        if el.mostra_rotulo:
            et = etiqueta(nome, 34 if lg.tipo not in ("p", "k", "o") else 40, self.ctx)
            if i not in self.pos_rotulo:
                self.pos_rotulo[i] = self._lugar_rotulo(el, x, y, et)
            ox, oy = self.pos_rotulo[i]
            ex, ey = x + ox, y + oy
            ex = max(et.width / 2 + 16, min(W - et.width / 2 - 16, ex))
            ey = max(et.height / 2 + 150, min(VIEW[3] + 40, ey))
            _colar(im, et, ex, ey, _back(idade / 0.35), 0.0, a)
        if el.tipo == "rota" and el.rotulo_fim and len(el.lugares) >= 2 and t >= el.t0 + el.dur:
            xf, yf, af = self._ponto(el.lugares[-1], t)
            et2 = etiqueta(el.lugares[-1].nome, 34 if el.lugares[-1].tipo not in ("p",) else 40, self.ctx)
            chave = ("fim", i)
            if chave not in self.pos_rotulo:
                self.pos_rotulo[chave] = self._lugar_rotulo(el, xf, yf, et2, fim=True)  # type: ignore[index]
            ox2, oy2 = self.pos_rotulo[chave]                                          # type: ignore[index]
            ex2 = max(et2.width / 2 + 16, min(W - et2.width / 2 - 16, xf + ox2))
            ey2 = max(et2.height / 2 + 150, min(VIEW[3] + 40, yf + oy2))
            _colar(im, et2, ex2, ey2, _back((t - el.t0 - el.dur) / 0.35), 0.0, af)

    def _centro_regiao(self, i: int, el: Elemento, t: float) -> tuple[float, float, float]:
        lg = el.lugares[0]
        if lg.tipo == "e" or lg.tipo == "k":
            return self._ponto(lg, t)
        lista = getattr(self.cam, "lista", [])
        p = next((x for x in lista if x.nome == lg.pais), None)
        if p is not None and lg.tipo == "p":
            la, lo = p.centro
            if _dist_graus((la, lo), (lg.lat, lg.lon)) < 25:
                return self.cam.tela(lg.lat, lg.lon, t)
        return self._ponto(lg, t)

    def _lugar_rotulo(self, el: Elemento, x: float, y: float, et: Image.Image, fim: bool = False) -> tuple[float, float]:
        cands = []
        if el.tipo == "icone" or (el.tipo == "rota" and fim and el.icone):
            cands = [(0, 58), (et.width / 2 + 40, 10), (-et.width / 2 - 40, 10), (0, 112),
                     (et.width / 2 + 80, -self.tam_ic * 0.5), (-et.width / 2 - 80, -self.tam_ic * 0.5)]
        elif el.tipo in ("pino", "rota"):
            cands = [(et.width / 2 + 36, 26), (-et.width / 2 - 36, 26), (0, 64), (0, -130), (0, 120)]
        else:
            cands = [(0, 0), (0, 80), (0, -80), (0, 150), (0, -150), (-et.width * 0.8, 40), (et.width * 0.8, 40),
                     (0, 230), (0, -230), (-et.width * 0.8, -110), (et.width * 0.8, -110)]
        for ox, oy in cands:
            cx, cy = x + ox, y + oy
            r = (cx - et.width / 2, cy - et.height / 2, cx + et.width / 2, cy + et.height / 2)
            fora = r[0] < 10 or r[2] > W - 10 or r[1] < 150 or r[3] > VIEW[3] + 80
            bate = any(not (r[2] < q[0] or r[0] > q[2] or r[3] < q[1] or r[1] > q[3]) for q in self.ret_rotulos)
            if not fora and not bate:
                self.ret_rotulos.append(r)
                return ox, oy
        ox, oy = cands[0]
        self.ret_rotulos.append((x + ox - et.width / 2, y + oy - et.height / 2, x + ox + et.width / 2,
                                 y + oy + et.height / 2))
        return ox, oy

    def _texto(self, im: Image.Image, i: int, el: Elemento, t: float) -> None:
        if not el.lugares:
            return
        x, y, a = self._ponto(el.lugares[0], t)
        if a <= 0.2:
            return
        idade = t - el.t0
        numero = bool(re.search(r"\d", el.texto))
        et = etiqueta(el.texto, 54 if numero else 46, self.ctx, AMARELO if numero else (255, 255, 255))
        k = (round(el.lugares[0].lat, 2), round(el.lugares[0].lon, 2))
        alto = self.ocupado.get(k, 0)
        if alto == 0:                                    # sozinho no lugar: um pontinho embaixo
            self._pino_pequeno(im, x, y, a, idade)
        if i not in self.pos_rotulo:
            self.pos_rotulo[i] = (0.0, {0: -70, 1: -170, 2: -self.tam_ic * 1.35}[alto])
        ox, oy = self.pos_rotulo[i]
        ex = max(et.width / 2 + 16, min(W - et.width / 2 - 16, x + ox))
        ey = max(et.height / 2 + 160, y + oy)
        ang = 3 * math.sin(idade * 2.2)
        _colar(im, et, ex, ey, _back(idade / 0.38), ang, a)

    def _enfeites(self, im: Image.Image, t: float) -> None:
        rosa = _rosa_img(118)
        ent = _ease((t - 0.2) / 0.9)
        _colar(im, rosa, 104, VIEW[3] - 80, 0.7 + 0.3 * ent, -200 * (1 - ent) + 4 * math.sin(t * 1.3), ent)
        nv = _nuvem_img(190)
        for k, (y, v, x0) in enumerate(((150, 16, 150), (205, -12, W - 170))):
            x = (x0 + v * t)
            _colar(im, nv, x, y + 6 * math.sin(t + k), 1.0 - 0.22 * k, 0.0, 0.94)


def _quique(x: float) -> float:
    x = _lim(x)
    n1, d1 = 7.5625, 2.75
    if x < 1 / d1:
        return n1 * x * x
    if x < 2 / d1:
        x -= 1.5 / d1
        return n1 * x * x + 0.75
    if x < 2.5 / d1:
        x -= 2.25 / d1
        return n1 * x * x + 0.9375
    x -= 2.625 / d1
    return n1 * x * x + 0.984375


def _icone(nome: str, tam: int, fase: int = 0, variante: int = 0) -> Image.Image:
    import fabrica_cenas as FC
    return FC.icone(nome, int(tam), int(fase) % 16, variante)


# ====================================================================== a cena inteira
def montar(c: Any, dur: float, ctx: Any, semente: int = 1, nomes: bool = True) -> tuple[Desenho, PlanoMapa]:
    plano = interpretar(getattr(c, "anim_dados", "") or "", getattr(c, "texto", "") or "", ctx)
    lista = paises(ctx)
    if not lista:
        plano.avisos.append("mapa: não consegui baixar o mapa-múndi; o mapa saiu sem os países")
    palavras = palavras_rel(c)
    cam: Any = None
    if not plano.globo:
        cam = MapaPlano(plano, lista, ctx, dur, semente, desenhar=False)
        if cam.altura() > 100:                       # não cabe em pé (a América inteira...): o globo
            plano.globo, cam = True, None
        else:
            cam.preparar()
            agendar(plano, palavras, dur, cam.t_z1 * 0.8)
    if plano.globo:
        agendar(plano, palavras, dur, 0.75)
        cam = Globo(plano, lista, ctx, dur, semente, _alvos(plano))
    return Desenho(plano, cam, ctx, dur, semente, nomes), plano


def quadros(c: Any, n: int, fps: int, ctx: Any, semente: int = 1, nomes: bool = True) -> Iterator[Image.Image]:
    """Os quadros da cena do mapa (RGB 1080x1920)."""
    dur = n / max(1, fps)
    try:
        des, plano = montar(c, dur, ctx, semente, nomes)
    except Exception as e:  # noqa: BLE001 — sem mapa, mas o vídeo sai
        avisos = getattr(ctx, "avisos", None)
        if isinstance(avisos, list):
            avisos.append(f"mapa: não consegui desenhar o mapa ({e}); usei o nome do lugar")
        yield from FA.quadros_frase((getattr(c, "anim_dados", "") or "mapa").split("|")[0], n, ctx)
        return
    avisos = getattr(ctx, "avisos", None)
    if isinstance(avisos, list):
        avisos.extend(plano.avisos)
    c.mapa_sfx = momentos_plano(plano, dur)
    for i in range(n):
        yield des.quadro(i / fps).convert("RGB")


def momentos_plano(plano: PlanoMapa, dur: float) -> list[tuple[str, float, float | None, float]]:
    ev: list[tuple[str, float, float | None, float]] = []
    for el in plano.elementos:
        if el.tipo == "rota":
            ev.append(("transicao", el.t0, None, 0.45))
        elif el.tipo == "icone" and el.acao in ("cair", "explodir"):
            ev.append(("impacto", el.tm, None, 0.9))
        elif el.tipo in ("pino", "texto", "icone"):
            ev.append(("tique", el.t0 + 0.05, None, 0.4))
    ev = [e for e in ev if 0 <= e[1] < dur]
    ev.sort(key=lambda e: e[1])
    out: list[tuple[str, float, float | None, float]] = []
    for e in ev:                                       # sem som em cima de som
        if out and e[1] - out[-1][1] < 0.3 and e[0] == "tique":
            continue
        out.append(e)
    return out[:6]


def momentos(c: Any, dur: float) -> list[tuple[str, float, float | None, float]]:
    return list(getattr(c, "mapa_sfx", []) or [])
