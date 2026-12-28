"""Template email per bahasa. DRAFT: bahasa non-Inggris ditulis AI, cek penutur asli sebelum kirim nyata.
Tidak ada klaim hasil/klien/angka."""

PLACEHOLDER = "[ISI: {}]"
SENDER_KEYS = ("SENDER_NAME", "SENDER_COMPANY")  # US juga butuh SENDER_ADDRESS (lihat US_FOOTER)

SIGN = "\n{sender_name}\n{sender_company}\n"

T = {
    "en": {
        1: ("Automation and AI agents for {company}",
            "Hi {first_name},\n\n"
            "I'm Rehan from Floit (https://floit.id), an automation agency. We build automations and custom AI "
            "agents for businesses: order and invoice handling, lead follow-up, reporting, syncing data between "
            "the tools you already use, or an AI agent tailored to a specific job in your business. No need to "
            "replace your current software.\n\n"
            "Two ways to work together:\n"
            "1. Project-based, with Floit: you name one process that eats your team's time, we scope it and build it.\n"
            "2. Full-time: I join your team as your in-house automation specialist.\n\n"
            "My work and experience: https://rehan.portfolio.floit.id\n\n"
            "If either option sounds useful, reply with one sentence about a task your team still does by hand. "
            "I'll tell you honestly whether it can be automated and which option fits.\n\n"
            "Best regards,\n" + SIGN),
        2: ("Re: Automation and AI agents for {company}",
            "Hi {first_name},\n\nA short follow-up. If automation or an AI agent isn't a priority right now, "
            "just reply \"no\". If it is, one sentence about a task that eats your team's time is all I need to "
            "tell you what's possible, as a project with Floit or as a full-time role.\n\n"
            "Best regards,\n" + SIGN),
    },
    "fr": {
        1: ("Automatisation et agents IA pour {company}",
            "Bonjour {first_name},\n\n"
            "Je suis Rehan, de Floit (https://floit.id), une agence d'automatisation. Nous concevons des "
            "automatisations et des agents IA sur mesure pour les entreprises : traitement des commandes et des "
            "factures, suivi des demandes clients, reporting, synchronisation des données entre vos outils "
            "actuels, ou un agent IA adapté à une tâche précise de votre activité. Pas besoin de changer vos "
            "logiciels.\n\n"
            "Deux façons de travailler ensemble :\n"
            "1. Par projet, avec Floit : vous nous désignez un processus qui fait perdre du temps à votre équipe, nous le cadrons et le réalisons.\n"
            "2. À temps plein : je rejoins votre équipe comme spécialiste de l'automatisation en interne.\n\n"
            "Mes réalisations et mon parcours : https://rehan.portfolio.floit.id\n\n"
            "Si l'une des deux options vous intéresse, répondez par une phrase sur une tâche que votre équipe "
            "fait encore à la main. Je vous dirai honnêtement si c'est automatisable et quelle option "
            "convient.\n\n"
            "Cordialement,\n" + SIGN),
        2: ("Re: Automatisation et agents IA pour {company}",
            "Bonjour {first_name},\n\nUne courte relance. Si l'automatisation ou un agent IA n'est pas une "
            "priorité, répondez simplement « non ». Sinon, une phrase sur une tâche qui prend du temps à votre "
            "équipe me suffit pour vous dire ce qui est possible, par projet avec Floit ou à temps plein.\n\n"
            "Cordialement,\n" + SIGN),
    },
    "no": {
        1: ("Kort spørsmål om manuelle rutiner hos {company}",
            "Hei {first_name},\n\n"
            "Jeg hjelper små og mellomstore bedrifter med å automatisere repetitivt kontorarbeid: ordre- og "
            "fakturahåndtering, oppfølging av henvendelser, rapportering og synkronisering av data mellom "
            "systemene dere allerede bruker. Dere trenger ikke bytte ut dagens programvare.\n\n"
            "Finnes det en oppgave teamet deres gjør for hånd hver uke som helst burde gått av seg selv? "
            "Ett enkelt svar holder, så sier jeg ærlig om det lar seg automatisere.\n\n"
            "Vennlig hilsen\n" + SIGN +
            "Hvis dette ikke er aktuelt, svar \"nei\", så tar jeg ikke kontakt igjen."),
        2: ("Re: Kort spørsmål om manuelle rutiner hos {company}",
            "Hei {first_name},\n\nEn kort oppfølging. Er automatisering ikke aktuelt nå, svar bare \"nei\". "
            "Ellers holder én setning om en oppgave som tar tid fra teamet deres, så kan jeg gi et nyttig "
            "svar.\n\nVennlig hilsen\n" + SIGN),
    },
    "et": {
        1: ("Lühike küsimus: kas {company} käsitsi tehtavaid töid saaks automatiseerida?",
            "Tere {first_name},\n\n"
            "Aitan väikestel ja keskmise suurusega ettevõtetel automatiseerida korduvat kontoritööd: "
            "tellimuste ja arvete töötlemine, päringutele vastamine, aruandlus ning andmete liigutamine "
            "olemasolevate tarkvaralahenduste vahel. Teie praegust tarkvara pole vaja välja vahetada.\n\n"
            "Kas on mõni ülesanne, mida teie meeskond teeb iga nädal käsitsi ja mis võiks ise toimida? "
            "Piisab ühest lausest, ja ütlen ausalt, kas see on automatiseeritav.\n\n"
            "Lugupidamisega\n" + SIGN +
            "Kui see pole asjakohane, vastake \"ei\", siis ma rohkem ei kirjuta."),
        2: ("Re: Lühike küsimus: kas {company} käsitsi tehtavaid töid saaks automatiseerida?",
            "Tere {first_name},\n\nLühike järelpärimine. Kui automatiseerimine pole praegu prioriteet, "
            "vastake lihtsalt \"ei\". Vastasel juhul piisab ühest lausest ülesande kohta, mis teie "
            "meeskonna aega sööb.\n\nLugupidamisega\n" + SIGN),
    },
}


def sender_fields(env):
    def get(k):
        v = env(k)
        return v if v else PLACEHOLDER.format(k)
    return {"sender_name": get("SENDER_NAME"), "sender_company": get("SENDER_COMPANY"),
            "site": get("SENDER_SITE"), "sender_address": get("SENDER_ADDRESS")}


# CAN-SPAM (penerima AS): identifikasi iklan, alamat pos, cara berhenti. Hanya ditambahkan untuk country US*.
US_FOOTER = ("\n--\nThis is a commercial message from {sender_company}, {sender_address}.\n"
             "If you'd rather not hear from me, reply \"unsubscribe\" and I won't email you again.\n")


def render(lang, step, lead, env):
    subject, body = T.get(lang, T["en"])[step]
    country = (lead.get("country") if hasattr(lead, "get") else None) or ""
    if country.upper().startswith("US"):
        body = body + US_FOOTER
    fields = dict(sender_fields(env), first_name=lead["first_name"] or "", company=lead["company"] or "")
    return subject.format(**fields), body.format(**fields)


def has_placeholder(text):
    return "[ISI:" in text
