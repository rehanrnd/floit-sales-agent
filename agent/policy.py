"""Kebijakan hukum per negara untuk cold email B2B. BUKAN nasihat hukum; hasil riset sesi 27 Nov 2026.

blocked     = butuh persetujuan sebelumnya (opt-in), termasuk email kerja berformat nama@perusahaan.
hold        = belum jelas / sumber saling bertentangan / belum diriset. Diperlakukan seperti blocked.
conditional = boleh dengan syarat (lihat note); syarat ditegakkan di kode bila bisa.
Negara yang tidak ada di tabel otomatis 'hold'. Agent TIDAK mengumpulkan, menyusun draf, atau mengirim
ke negara blocked/hold. Mengubah status di sini harus disengaja (ubah kode + commit), bukan lewat .env.
"""

POLICY = {
    "NO": ("blocked", "Markedsføringsloven §15: opt-in, termasuk email kerja pribadi (Forbrukertilsynet, terverifikasi)."),
    "DE": ("blocked", "UWG §7: opt-in bahkan untuk B2B (sumber sekunder sepakat)."),
    "AT": ("blocked", "Opt-in (sumber sekunder; belum dicek ke teks UU)."),
    "DK": ("hold", "Sumber bertentangan (satu menyebut risiko rendah, belum dicek primer)."),
    "IT": ("hold", "Sumber bertentangan."),
    "ES": ("hold", "Sumber bertentangan (LSSI)."),
    "PL": ("hold", "Sumber bertentangan."),
    "NL": ("hold", "Email ke alamat perusahaan belum jelas; usaha tanpa badan hukum butuh persetujuan (Telecomwet 11.7)."),
    "EE": ("hold", "Sumber sekunder: B2B dikecualikan, tapi teks UU (Riigi Teataja) belum dicek."),
    "AU": ("hold", "Spam Act: persetujuan tersirat hanya bila alamat dipublikasikan; alamat kita hasil tebakan."),
    "CA": ("hold", "CASL: persetujuan tersirat hanya untuk alamat yang dipublikasikan sendiri oleh penerima."),
    "AE": ("hold", "Belum diriset."),
    "GB": ("conditional", "PECR: boleh ke badan hukum (Ltd/LLP/PLC); sole trader dan sebagian partnership butuh persetujuan (ICO)."),
    "FR": ("conditional", "CPCE L.34-5: opt-out B2B boleh bila isi relevan dengan profesi penerima; wajib info sumber data dan hak menolak (CNIL)."),
    "US": ("conditional", "CAN-SPAM: opt-out + alamat fisik. Belum diverifikasi ke sumber pada sesi ini."),
}


def base(country):
    return (country or "").split("-")[0].upper()  # US-CT -> US


def status(country):
    return POLICY.get(base(country), ("hold", "Belum diriset."))[0]


def note(country):
    return POLICY.get(base(country), ("hold", "Belum diriset."))[1]


def allowed(country):
    return status(country) in ("conditional", "allowed")


def require(country):
    """Dipakai skrip sumber lama: berhenti bila negara tidak diizinkan."""
    if not allowed(country):
        raise SystemExit(f"Negara {country} diblokir kebijakan ({status(country)}): {note(country)}")


def allowed_subset(countries):
    return {c for c in countries if allowed(c)}
