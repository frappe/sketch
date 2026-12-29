# Copyright (c) 2026, Faris Ansari and contributors
# For license information, please see license.txt

"""Which email domains belong to a person's mail provider and not to an organisation.

"Anyone at gmail.com" would be a large part of the internet, so none of these is ever an
organisation. The list holds the large free providers, the internet providers that hand
out mailboxes, and the addresses that only forward mail or that anybody can read.
"""

import re

#: Providers with a domain per country: yahoo.co.in, hotmail.fr, gmx.at, live.com.au.
_EVERY_COUNTRY = re.compile(
	r"(?:yahoo|ymail|hotmail|outlook|live|msn|gmx|yandex|gmail|aol)\.(?:com|net|[a-z]{2}|(?:co|com)\.[a-z]{2})"
)

_DOMAINS = frozenset(
	"""
	googlemail.com rocketmail.com myyahoo.com yahoodns.net passport.com windowslive.com
	icloud.com me.com mac.com privaterelay.appleid.com
	proton.me protonmail.com protonmail.ch pm.me tutanota.com tutanota.de tuta.com tuta.io tutamail.com keemail.me
	fastmail.com fastmail.fm hey.com hushmail.com mailfence.com posteo.de posteo.net mailbox.org disroot.org
	riseup.net startmail.com runbox.com duck.com mozmail.com simplelogin.com simplelogin.co slmail.me
	anonaddy.me passmail.net mailinator.com yopmail.com
	zoho.com zoho.in zoho.eu zohomail.com zohomail.in zohomail.eu
	mail.com email.com usa.com post.com europe.com asia.com engineer.com consultant.com inbox.com
	dr.com techie.com accountant.com myself.com iname.com
	aim.com wow.com netscape.net love.com ya.ru narod.ru mail.ru inbox.ru list.ru bk.ru internet.ru rambler.ru
	ukr.net i.ua meta.ua bigmir.net abv.bg seznam.cz email.cz centrum.cz atlas.cz azet.sk zoznam.sk
	wp.pl o2.pl interia.pl onet.pl op.pl poczta.onet.pl freemail.hu citromail.hu
	web.de t-online.de freenet.de arcor.de online.de 1und1.de vodafone.de kabelmail.de
	orange.fr wanadoo.fr free.fr laposte.net sfr.fr neuf.fr bbox.fr numericable.fr
	libero.it virgilio.it tiscali.it alice.it tin.it tim.it fastwebnet.it inwind.it iol.it poste.it
	telefonica.net terra.es sapo.pt telenet.be skynet.be ziggo.nl kpnmail.nl planet.nl home.nl xs4all.nl hetnet.nl
	bluewin.ch sunrise.ch hispeed.ch chello.at aon.at telia.com online.no
	btinternet.com sky.com talktalk.net virginmedia.com ntlworld.com blueyonder.co.uk tiscali.co.uk eircom.net
	comcast.net verizon.net att.net sbcglobal.net bellsouth.net cox.net charter.net earthlink.net juno.com
	optonline.net roadrunner.com rr.com frontier.com frontiernet.net windstream.net centurylink.net q.com
	rogers.com shaw.ca bell.net sympatico.ca telus.net videotron.ca
	bigpond.com bigpond.net.au optusnet.com.au iinet.net.au tpg.com.au xtra.co.nz
	qq.com foxmail.com 163.com 126.com yeah.net sina.com sina.cn sohu.com aliyun.com 139.com 189.cn 21cn.com
	naver.com hanmail.net daum.net nate.com kakao.com docomo.ne.jp ezweb.ne.jp softbank.ne.jp i.softbank.jp
	rediffmail.com rediff.com sify.com indiatimes.com
	uol.com.br bol.com.br terra.com.br ig.com.br globo.com globomail.com r7.com
	walla.co.il walla.com
	users.noreply.github.com
	""".split()
)


def domain_of(email: str) -> str:
	return (email or "").rpartition("@")[2].strip().lower()


def is_personal(email: str) -> bool:
	domain = domain_of(email)
	return not domain or domain in _DOMAINS or bool(_EVERY_COUNTRY.fullmatch(domain))
