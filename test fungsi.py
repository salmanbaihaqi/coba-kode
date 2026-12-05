import os
import math
import random
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components


# ==============================================================================
# 1. FUNGSI PERHITUNGAN HIDROLIKA & RE-DESAIN OTOMATIS (yan ini udah ku ubah sesuai flowchart sam algoritma yang udah di acc pa indradi)
# ==============================================================================
def hitung_koefisien_korelasi(n=0.0, ks=0.0, C=0.0, R=1.0):
    if n > 0:
        n_hasil, ks_hasil = n, 1.0 / n
        C_hasil = (1.0 / n) * (R ** (1.0 / 6.0)) if R > 0 else 0.0
    elif ks > 0:
        ks_hasil, n_hasil = ks, 1.0 / ks
        C_hasil = ks * (R ** (1.0 / 6.0)) if R > 0 else 0.0
    elif C > 0:
        C_hasil = C
        n_hasil = (R ** (1.0 / 6.0)) / C if R > 0 else 0.025
        ks_hasil = 1.0 / n_hasil if n_hasil > 0 else 40.0
    else:
        n_hasil, ks_hasil, C_hasil = 0.025, 40.0, 45.0
    return n_hasil, ks_hasil, C_hasil


def hitung_geometri(kategori, b, y, z=0.0, D_pipe=0.0):
    kat = kategori.lower()
    if "segiempat" in kat or "rectangular" in kat:
        A, P, B = b * y, b + (2.0 * y), b
    elif "trapesium" in kat or "trapezoidal" in kat:
        A = (b + (z * y)) * y
        P = b + (2.0 * y * math.sqrt(1.0 + (z**2.0)))
        B = b + (2.0 * z * y)
    elif "lingkaran" in kat or "circular" in kat or "pipa" in kat:
        if y >= D_pipe and D_pipe > 0:
            y = D_pipe
        r = D_pipe / 2.0 if D_pipe > 0 else 1.0
        cos_val = max(-1.0, min(1.0, (r - y) / r)) if r > 0 else 0.0
        alpha = 2.0 * math.acos(cos_val)
        A = (alpha - math.sin(alpha)) * (D_pipe**2.0) / 8.0 if D_pipe > 0 else 0.0
        P = alpha * r
        B = 2.0 * math.sqrt(max(0.0, (r**2.0) - ((r - y) ** 2.0))) if y < D_pipe else 0.001
    else:
        A, P, B = 0.0, 1.0, 1.0

    R = A / P if P > 0 else 0.0
    return A, P, R, B


def evaluasi_efisiensi_penampang(kategori, b, y, z=0.0, D_pipe=0.0):
    kat = kategori.lower()
    if y <= 0:
        return "Belum Terdefinisi"
    if "segiempat" in kat or "rectangular" in kat:
        rasio = b / y
        return (
            "Penampang Hidrolis Efisien (b = 2y)"
            if abs(rasio - 2.0) < 0.05
            else f"Penampang Tidak Efisien (Rasio b/y = {rasio:.2f}, idealnya b = 2y)"
        )
    elif "trapesium" in kat or "trapezoidal" in kat:
        z_id, b_id = 1.0 / math.sqrt(3.0), (2.0 / math.sqrt(3.0)) * y
        if abs(z - z_id) < 0.05 and (abs(b - b_id) < 0.05 if b > 0 else False):
            return "Penampang Hidrolis Efisien (z = 0.577, b = 1.155y)"
        return f"Penampang Tidak Efisien (z = {z:.4f}, idealnya z = 0.5773 & b = 1.1547y)"
    elif "lingkaran" in kat or "circular" in kat or "pipa" in kat:
        if D_pipe > 0:
            y_id = 0.5 * D_pipe
            return (
                "Penampang Hidrolis Efisien (y = 0.5D)"
                if abs(y - y_id) < 0.005
                else f"Penampang Tidak Efisien (y = {y:.4f} m, idealnya y = 0.5D = {y_id:.4f} m)"
            )
        return "Penampang Lingkaran"
    return "Bentuk Bebas"


def hitung_kecepatan(rumus, A, P, R, S0, n=0.025, ks=40.0, C=45.0):
    rumus = rumus.lower()
    if rumus == "manning":
        n_p = n if n > 0 else (1.0 / ks if ks > 0 else 0.025)
        return (1.0 / n_p) * (R ** (2.0 / 3.0)) * math.sqrt(S0)
    elif rumus == "strickler":
        ks_p = ks if ks > 0 else (1.0 / n if n > 0 else 40.0)
        return ks_p * (R ** (2.0 / 3.0)) * math.sqrt(S0)
    elif rumus == "chezy":
        C_p = C if C > 0 else ((1.0 / n) * (R ** (1.0 / 6.0)) if n > 0 else 45.0)
        return C_p * math.sqrt(R * S0)
    elif rumus == "korelasi":
        n_eff, _, _ = hitung_koefisien_korelasi(n, ks, C, R)
        return (1.0 / n_eff) * (R ** (2.0 / 3.0)) * math.sqrt(S0) if n_eff > 0 else 0.0
    return 0.0


def cari_kedalaman_normal(rumus, Q_target, S0, kategori, b, z=0.0, D_pipe=0.0, n=0.025, ks=40.0, C=45.0):
    y_min = 0.001
    kat = kategori.lower()
    y_max = D_pipe if (("lingkaran" in kat or "pipa" in kat) and D_pipe > 0) else 20.0

    for _ in range(200):
        y_mid = (y_min + y_max) / 2.0
        A, P, R, _ = hitung_geometri(kategori, b, y_mid, z, D_pipe)
        Q_calc = A * hitung_kecepatan(rumus, A, P, R, S0, n, ks, C)
        if abs(Q_calc - Q_target) < 0.0001:
            return y_mid
        if Q_calc < Q_target:
            y_min = y_mid
        else:
            y_max = y_mid
    return (y_min + y_max) / 2.0


def modul_redesain_superkritis(Q, S0_lama, kategori_lama, b_lama, z_lama, n_lama, ks_lama, C_lama):
    n_p = n_lama if n_lama > 0 else (1.0 / ks_lama if ks_lama > 0 else 0.025)
    S0_efisien = S0_lama / 4.0
    iterasi = 1

    def hitung_desain(S0_cur):
        K = (n_p * Q) / math.sqrt(S0_cur)
        if "segiempat" in kategori_lama.lower():
            kat_b, z_b = "Segiempat Efisien", 0.0
            yn_b = 0.917 * (K ** (3.0 / 8.0))
            b_b = 2.0 * yn_b
        else:
            kat_b, z_b = "Trapesium Efisien", 1.0 / math.sqrt(3.0)
            yn_b = 0.968 * (K ** (3.0 / 8.0))
            b_b = (2.0 / math.sqrt(3.0)) * yn_b

        A_b, P_b, R_b, B_b = hitung_geometri(kat_b, b_b, yn_b, z_b)
        V_b = hitung_kecepatan("manning", A_b, P_b, R_b, S0_cur, n_p)
        D_h = A_b / B_b if B_b > 0 else 0.001
        Fr_b = V_b / math.sqrt(9.81 * D_h)
        return kat_b, b_b, yn_b, z_b, R_b, V_b, Fr_b

    kat_b, b_b, yn_b, z_b, R_b, V_b, Fr_b = hitung_desain(S0_efisien)
    while Fr_b > 1.0 and iterasi < 500:
        iterasi += 1
        S0_efisien *= 0.90
        kat_b, b_b, yn_b, z_b, R_b, V_b, Fr_b = hitung_desain(S0_efisien)

    n_kor, ks_kor, C_kor = hitung_koefisien_korelasi(n_p, 0, 0, R_b)
    return {
        "iterasi": iterasi,
        "kategori_baru": kat_b,
        "S0_efisien": S0_efisien,
        "S0_lama": S0_lama,
        "yn_baru": yn_b,
        "b_baru": b_b,
        "z_baru": z_b,
        "V_baru": V_b,
        "Fr_baru": Fr_b,
        "n_kor": n_kor,
        "ks_kor": ks_kor,
        "C_kor": C_kor,
    }


def _ambil_float(baris, col1, col2, default=0.0):
    val = baris.get(col1, baris.get(col2, default))
    return float(default) if (pd.isna(val) or str(val).strip() == "") else float(val)


def proses_semua_soal(df, pilihan="1", seed=42):
    g = 9.81
    rng = random.Random(seed)
    map_pilihan = {"1": "manning", "2": "strickler", "3": "chezy", "4": "korelasi"}
    hasil = []

    for idx, baris in df.iterrows():
        rumus_pilihan = (
            rng.choice(["manning", "strickler", "chezy", "korelasi"])
            if pilihan == "5"
            else map_pilihan.get(pilihan, str(baris.get("Rumus_Utama", baris.get("rumus", "manning"))).lower())
        )

        id_soal = str(baris.get("ID_Soal", baris.get("id_soal", f"SOAL-{idx+1:02d}")))
        kategori = str(baris.get("Kategori_Saluran", baris.get("bentuk", "Trapesium")))
        tipe = str(baris.get("Tipe_Perhitungan", baris.get("tipe_analisis", "hitung_yn")))
        Q_in = _ambil_float(baris, "Debit_Q_m3s", "Q", 0.0)
        yn_in = _ambil_float(baris, "Kedalaman_yn_m", "yn_input", 0.0)
        S0_in = _ambil_float(baris, "Kemiringan_S0", "S0", 0.0004)
        b_in = _ambil_float(baris, "Lebar_b_m", "b", 0.0)
        z_in = _ambil_float(baris, "Kemiringan_Tebing_z", "z", 0.0)
        D_pipe = _ambil_float(baris, "Diameter_Pipa_m", "D_pipe", 0.0)
        n_in = _ambil_float(baris, "Manning_n", "n", 0.0)
        ks_in = _ambil_float(baris, "Strickler_ks", "ks", 0.0)
        C_in = _ambil_float(baris, "Chezy_C", "C", 0.0)
        ket = str(baris.get("Deskripsi_Tugas", baris.get("keterangan", "")))

        tipe_lower = tipe.lower()
        if "kedalaman" in tipe_lower or "hitung_yn" in tipe_lower:
            yn_hasil = cari_kedalaman_normal(rumus_pilihan, Q_in, S0_in, kategori, b_in, z_in, D_pipe, n_in, ks_in, C_in)
            b_hasil, z_hasil, Q_hasil, S0_hasil = b_in, z_in, Q_in, S0_in
        elif "debit" in tipe_lower or "hitung_q" in tipe_lower:
            yn_hasil, b_hasil, z_hasil, S0_hasil = yn_in, b_in, z_in, S0_in
            A, P, R, _ = hitung_geometri(kategori, b_hasil, yn_hasil, z_hasil, D_pipe)
            Q_hasil = A * hitung_kecepatan(rumus_pilihan, A, P, R, S0_hasil, n_in, ks_in, C_in)
        elif "kemiringan" in tipe_lower or "hitung_s0" in tipe_lower:
            yn_hasil, b_hasil, z_hasil, Q_hasil = yn_in, b_in, z_in, Q_in
            A, P, R, _ = hitung_geometri(kategori, b_hasil, yn_hasil, z_hasil, D_pipe)
            if rumus_pilihan == "manning":
                S0_hasil = (((n_in if n_in > 0 else 0.025) * Q_hasil) / (A * (R ** (2.0 / 3.0)))) ** 2.0
            elif rumus_pilihan == "strickler":
                S0_hasil = (Q_hasil / ((ks_in if ks_in > 0 else 40.0) * A * (R ** (2.0 / 3.0)))) ** 2.0
            else:
                S0_hasil = (Q_hasil / ((C_in if C_in > 0 else 45.0) * A * math.sqrt(R))) ** 2.0
        elif "desain" in tipe_lower or "efisien" in tipe_lower:
            Q_hasil, S0_hasil = Q_in, S0_in
            n_p = n_in if n_in > 0 else (1.0 / ks_in if ks_in > 0 else 0.025)
            K = (n_p * Q_hasil) / math.sqrt(S0_hasil)
            if "segiempat" in kategori.lower():
                yn_hasil = 0.917 * (K ** (3.0 / 8.0))
                b_hasil, z_hasil = 2.0 * yn_hasil, 0.0
            else:
                yn_hasil = 0.968 * (K ** (3.0 / 8.0))
                b_hasil, z_hasil = (2.0 / math.sqrt(3.0)) * yn_hasil, 1.0 / math.sqrt(3.0)
        else:
            yn_hasil, b_hasil, z_hasil, Q_hasil, S0_hasil = yn_in, b_in, z_in, Q_in, S0_in

        A_ak, P_ak, R_ak, B_ak = hitung_geometri(kategori, b_hasil, yn_hasil, z_hasil, D_pipe)
        V_ak = hitung_kecepatan(rumus_pilihan, A_ak, P_ak, R_ak, S0_hasil, n_in, ks_in, C_in)
        n_kor, ks_kor, C_kor = hitung_koefisien_korelasi(n_in, ks_in, C_in, R_ak)

        D_hidrolis = A_ak / B_ak if B_ak > 0 else 0.001
        Fr = V_ak / math.sqrt(g * D_hidrolis) if D_hidrolis > 0 else 0.0
        rezim = (
            "Subkritis (Aliran Tenang & Lambat)"
            if Fr < 0.98
            else ("Kritis (Transisi Aliran)" if Fr <= 1.02 else "Superkritis (Aliran Sangat Deras)")
        )
        status_v = (
            "Bahaya Pengendapan Lumpur (V < 0.6 m/s)"
            if V_ak < 0.6
            else ("Bahaya Erosi Dinding (V > 3.0 m/s)" if V_ak > 3.0 else "Aman & Ideal (0.6 - 3.0 m/s)")
        )
        redesain = modul_redesain_superkritis(Q_hasil, S0_hasil, kategori, b_hasil, z_hasil, n_in, ks_in, C_in) if Fr > 1.00 else None

        hasil.append({
            "no": idx + 1, "id_soal": id_soal, "ket": ket, "kategori": kategori, "tipe": tipe,
            "rumus": rumus_pilihan.upper(), "yn": yn_hasil, "b": b_hasil, "z": z_hasil,
            "D_pipe": D_pipe, "Q": Q_hasil, "S0": S0_hasil, "A": A_ak, "P": P_ak, "R": R_ak,
            "V": V_ak, "Fr": Fr, "rezim": rezim, "status_v": status_v,
            "status_efisiensi": evaluasi_efisiensi_penampang(kategori, b_hasil, yn_hasil, z_hasil, D_pipe),
            "n_kor": n_kor, "ks_kor": ks_kor, "C_kor": C_kor, "redesain": redesain,
        })
    return hasil


def get_demo_soal():
    return pd.DataFrame([
        {"ID_Soal": "SOAL-01", "Deskripsi_Tugas": "Hitung kedalaman normal saluran irigasi trapesium", "Kategori_Saluran": "Trapesium", "Tipe_Perhitungan": "hitung_yn", "Debit_Q_m3s": 4.5, "Kedalaman_yn_m": 0.0, "Kemiringan_S0": 0.0005, "Lebar_b_m": 2.5, "Kemiringan_Tebing_z": 1.5, "Diameter_Pipa_m": 0.0, "Manning_n": 0.025, "Strickler_ks": 40.0, "Chezy_C": 0.0},
        {"ID_Soal": "SOAL-02", "Deskripsi_Tugas": "Hitung debit aliran saluran drainase segiempat", "Kategori_Saluran": "Segiempat", "Tipe_Perhitungan": "hitung_q", "Debit_Q_m3s": 0.0, "Kedalaman_yn_m": 1.2, "Kemiringan_S0": 0.0008, "Lebar_b_m": 2.4, "Kemiringan_Tebing_z": 0.0, "Diameter_Pipa_m": 0.0, "Manning_n": 0.015, "Strickler_ks": 66.67, "Chezy_C": 0.0},
        {"ID_Soal": "SOAL-03", "Deskripsi_Tugas": "Evaluasi gorong-gorong pipa lingkaran bawah jalan", "Kategori_Saluran": "Lingkaran", "Tipe_Perhitungan": "hitung_yn", "Debit_Q_m3s": 1.2, "Kedalaman_yn_m": 0.0, "Kemiringan_S0": 0.002, "Lebar_b_m": 0.0, "Kemiringan_Tebing_z": 0.0, "Diameter_Pipa_m": 1.5, "Manning_n": 0.013, "Strickler_ks": 76.92, "Chezy_C": 0.0},
        {"ID_Soal": "SOAL-04", "Deskripsi_Tugas": "Saluran curam berpotensi superkritis & uji re-desain", "Kategori_Saluran": "Segiempat", "Tipe_Perhitungan": "hitung_yn", "Debit_Q_m3s": 8.0, "Kedalaman_yn_m": 0.0, "Kemiringan_S0": 0.025, "Lebar_b_m": 2.0, "Kemiringan_Tebing_z": 0.0, "Diameter_Pipa_m": 0.0, "Manning_n": 0.014, "Strickler_ks": 71.43, "Chezy_C": 0.0},
    ])


# ==============================================================================
# 2. KOMPONEN VISUAL CANVAS & ANIMASI SALURAN
# ==============================================================================
def render_animasi_saluran(kategori, b, yn, z, D_pipe, V, Fr, judul="Visualisasi Aliran"):
    kat = kategori.lower()
    bentuk_js = "lingkaran" if ("lingkaran" in kat or "pipa" in kat) else ("segiempat" if "segiempat" in kat else "trapesium")

    if Fr < 0.98:
        w_atas, w_bawah = "rgba(6, 182, 212, 0.75)", "rgba(14, 116, 144, 0.92)"
        label_rezim, badge_bg, badge_fg = f"SUBKRITIS (Fr = {Fr:.4f})", "#ccfbf1", "#115e59"
    elif Fr <= 1.02:
        w_atas, w_bawah = "rgba(245, 158, 11, 0.78)", "rgba(180, 83, 9, 0.92)"
        label_rezim, badge_bg, badge_fg = f"KRITIS (Fr = {Fr:.4f})", "#fef3c7", "#92400e"
    else:
        w_atas, w_bawah = "rgba(239, 68, 68, 0.78)", "rgba(153, 27, 27, 0.92)"
        label_rezim, badge_bg, badge_fg = f"SUPERKRITIS (Fr = {Fr:.4f})", "#fee2e2", "#991b1b"

    html_code = f"""
    <!DOCTYPE html><html><head><style>
      body {{ margin:0; padding:0; font-family:'Segoe UI',sans-serif; background:transparent; }}
      .card {{ background:linear-gradient(180deg,#ffffff 0%,#f0fdfa 100%); border:1px solid #99f6e4; border-radius:12px; padding:12px 16px; }}
      .bar {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; }}
      .title {{ font-size:13px; font-weight:700; color:#042f2e; }}
      .badge {{ font-size:11px; font-weight:700; padding:3px 10px; border-radius:999px; background:{badge_bg}; color:{badge_fg}; }}
      canvas {{ width:100%; height:245px; display:block; border-radius:8px; background:#ffffff; border:1px dashed #5eead4; }}
    </style></head><body>
      <div class="card">
        <div class="bar"><span class="title">🌊 {judul} ({kategori})</span><span class="badge">{label_rezim} | V = {V:.4f} m/s</span></div>
        <canvas id="c" width="760" height="245"></canvas>
      </div>
      <script>
        const canvas = document.getElementById('c'), ctx = canvas.getContext('2d');
        const bentuk = "{bentuk_js}", bVal = {max(b,0.01)}, ynVal = {max(yn,0.01)}, zVal = {max(z,0.0)}, dPipe = {max(D_pipe,0.01)}, vel = {max(V,0.05)}, fr = {max(Fr,0.0)};
        const pts = Array.from({{length:28}}, () => ({{rx:Math.random(), ry:Math.random(), s:1.8+Math.random()*2}}));
        let phase = 0;
        function draw() {{
          ctx.clearRect(0,0,canvas.width,canvas.height);
          const W=canvas.width, H=canvas.height, cx=W*0.45, botY=H-40, maxH=H-78, maxW=W*0.56;
          phase += Math.min(0.30, 0.03 + vel*0.04);
          const amp = fr>1.02 ? 6 : (fr>=0.98 ? 3.5 : 2), freq = fr>1.02 ? 0.07 : 0.04;
          ctx.save();
          if (bentuk === "lingkaran") {{
            const rad = Math.min(maxH*0.46, maxW*0.35), cy = botY-rad;
            const surfY = botY - Math.min(1, Math.max(0.02, ynVal/dPipe))*(2*rad);
            ctx.save(); ctx.beginPath(); ctx.arc(cx,cy,rad,0,Math.PI*2); ctx.clip();
            const g = ctx.createLinearGradient(0,surfY,0,botY); g.addColorStop(0,"{w_atas}"); g.addColorStop(1,"{w_bawah}");
            ctx.beginPath(); ctx.moveTo(cx-rad-10,botY+10);
            for(let x=cx-rad-5;x<=cx+rad+5;x+=4) ctx.lineTo(x, surfY+Math.sin(x*freq+phase)*amp);
            ctx.lineTo(cx+rad+10,botY+10); ctx.closePath(); ctx.fillStyle=g; ctx.fill();
            ctx.fillStyle="rgba(255,255,255,0.85)";
            pts.forEach(p=>{{ p.rx+=(0.004+vel*0.0045); if(p.rx>1)p.rx=0; ctx.beginPath(); ctx.arc((cx-rad)+p.rx*2*rad, surfY+6+p.ry*Math.max(4,botY-surfY-10), p.s, 0, Math.PI*2); ctx.fill(); }});
            ctx.restore();
            ctx.beginPath(); ctx.arc(cx,cy,rad,0,Math.PI*2); ctx.lineWidth=4.5; ctx.strokeStyle="#134e4a"; ctx.stroke();
            dimY(cx+rad+24, surfY, botY, `yn = ${{ynVal.toFixed(4)}} m`);
            ctx.fillStyle="#134e4a"; ctx.font="bold 12px sans-serif"; ctx.fillText(`Diameter Pipa D = ${{dPipe.toFixed(4)}} m`, cx-65, botY+24);
          }} else {{
            const yTot=ynVal*1.35, topW=bVal+2*zVal*yTot, sc=Math.min(maxH/yTot, maxW/Math.max(topW,0.5));
            const bP=bVal*sc, yP=yTot*sc, ynP=ynVal*sc, tWP=topW*sc, wWP=(bVal+2*zVal*ynVal)*sc;
            const xBL=cx-bP/2, xBR=cx+bP/2, xTL=cx-tWP/2, xTR=cx+tWP/2, topY=botY-yP, surfY=botY-ynP;
            ctx.save(); ctx.beginPath(); ctx.moveTo(xTL,topY); ctx.lineTo(xBL,botY); ctx.lineTo(xBR,botY); ctx.lineTo(xTR,topY); ctx.closePath(); ctx.clip();
            const g = ctx.createLinearGradient(0,surfY,0,botY); g.addColorStop(0,"{w_atas}"); g.addColorStop(1,"{w_bawah}");
            ctx.beginPath(); ctx.moveTo(xTL-10,botY+5);
            for(let x=xTL-5;x<=xTR+5;x+=4) ctx.lineTo(x, surfY+Math.sin(x*freq+phase)*amp);
            ctx.lineTo(xTR+10,botY+5); ctx.closePath(); ctx.fillStyle=g; ctx.fill();
            ctx.fillStyle="rgba(255,255,255,0.85)";
            pts.forEach(p=>{{ p.rx+=(0.004+vel*0.0045); if(p.rx>1)p.rx=0; ctx.beginPath(); ctx.arc((cx-wWP/2)+p.rx*Math.max(10,wWP), surfY+5+p.ry*Math.max(4,botY-surfY-9), p.s, 0, Math.PI*2); ctx.fill(); }});
            ctx.restore();
            ctx.beginPath(); ctx.moveTo(xTL,topY); ctx.lineTo(xBL,botY); ctx.lineTo(xBR,botY); ctx.lineTo(xTR,topY);
            ctx.lineWidth=4.5; ctx.lineCap="round"; ctx.lineJoin="round"; ctx.strokeStyle="#134e4a"; ctx.stroke();
            dimY(xTR+22, surfY, botY, `yn = ${{ynVal.toFixed(4)}} m`);
            ctx.fillStyle="#134e4a"; ctx.font="bold 12px sans-serif"; ctx.textAlign="center";
            ctx.fillText(`Lebar Dasar b = ${{bVal.toFixed(4)}} m` + (zVal>0 ? `  |  z = ${{zVal.toFixed(4)}}` : ""), cx, botY+24);
          }}
          ctx.restore(); requestAnimationFrame(draw);
        }}
        function dimY(x, y1, y2, lbl) {{
          ctx.save(); ctx.strokeStyle="#0d9488"; ctx.fillStyle="#0f766e"; ctx.lineWidth=1.5; ctx.setLineDash([3,3]);
          ctx.beginPath(); ctx.moveTo(x,y1); ctx.lineTo(x,y2); ctx.stroke(); ctx.setLineDash([]);
          ctx.beginPath(); ctx.moveTo(x-5,y1); ctx.lineTo(x+5,y1); ctx.moveTo(x-5,y2); ctx.lineTo(x+5,y2); ctx.stroke();
          ctx.font="bold 12px sans-serif"; ctx.textAlign="left"; ctx.fillText(lbl, x+10, (y1+y2)/2+4); ctx.restore();
        }}
        draw();
      </script>
    </body></html>
    """
    components.html(html_code, height=305)


# ==============================================================================
# 3. PANDUAN SINGKAT YANG MUNCUL PAS (ONBOARDING PENGGUNA BARU)
# ==============================================================================
def _tutup_tutorial():
    st.session_state["show_tutorial"] = False
    st.session_state["tutorial_step"] = 1


@st.dialog("🌊 Panduan Singkat Program Hidrolika", width="large")
def show_tutorial_dialog():
    step = st.session_state.get("tutorial_step", 1)
    st.progress(step / 3, text=f"📘 Panduan Cepat ({step} dari 3)")

    if step == 1:
        st.markdown("### 🌊 1. Apa itu Web Hidrolika Saluran Terbuka?")
        st.write(
            "Web ini menghitung otomatis dimensi saluran (**🏢 Segiempat, 🌾 Trapesium, 🚇 Lingkaran**), "
            "kecepatan aliran (**Manning, Strickler, Chezy, Korelasi**), evaluasi **Angka Froude ($Fr$)**, "
            "dan **🛠️ Re-Desain Otomatis** jika aliran terlalu deras (*superkritis*)."
        )
    elif step == 2:
        st.markdown("### 🚀 2. Cara Memulai (Sangat Mudah!)")
        st.markdown(
            """
            1. **📂 Langkah 1 (Input Data):** Unggah file CSV soal Anda atau klik **✨ Muat Soal Demo**.
            2. **📚 Langkah 2 & 📊 Langkah 3:** Baca ringkasan teori/animasi dan cek tabel rekap hasil keseluruhan.
            3. **📌 Langkah 4 (Detail & Animasi):** Pilih metode rumus kecepatan untuk melihat rincian hasil dan animasi air bergerak.
            """
        )
    else:
        st.markdown("### 🧭 3. Navigasi Terarah di Setiap Halaman")
        st.info("💡 Anda tidak perlu bingung klik ke mana — di bagian bawah setiap halaman sudah disediakan tombol **➡️ Lanjut ke Langkah Berikutnya**.")

    st.markdown("---")
    c1, c2, c3 = st.columns(3)
    with c1:
        if step > 1:
            if st.button("⬅️ Sebelumnya", key="btn_tut_prev", use_container_width=True):
                st.session_state["tutorial_step"] = step - 1
                st.session_state["show_tutorial"] = True
                st.rerun()
    with c2:
        if step < 3:
            if st.button("⏭️ Lewati", key="btn_tut_skip", use_container_width=True):
                _tutup_tutorial()
                st.rerun()
    with c3:
        if step < 3:
            if st.button("Lanjut ➡️", key="btn_tut_next", type="primary", use_container_width=True):
                st.session_state["tutorial_step"] = step + 1
                st.session_state["show_tutorial"] = True
                st.rerun()
        else:
            if st.button("🚀 Mulai Sekarang", key="btn_tut_done", type="primary", use_container_width=True):
                _tutup_tutorial()
                st.rerun()


# ==============================================================================
# 4. APLIKASI UTAMA STREAMLIT
# ==============================================================================
def main():
    st.set_page_config(page_title="Hidrolika Saluran Terbuka", page_icon="🌊", layout="wide")

    # Tema Warna Keairan: Marine Teal & Aqua Cyan (Background Sidebar & Badge Fr Ijo Toska)
    st.markdown(
        """
        <style>
        .stApp { background-color: #F0FDFA; color: #134E4A; }
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #042F2E 0%, #115E59 100%);
        }
        section[data-testid="stSidebar"] * { color: #CCFBF1 !important; }
        section[data-testid="stSidebar"] code {
            background-color: #0F766E !important;
            color: #F0FDFA !important;
            border: 1px solid #2DD4BF !important;
            padding: 2px 7px !important;
            border-radius: 6px !important;
            font-weight: 700 !important;
        }
        section[data-testid="stSidebar"] .stButton button {
            background: rgba(45, 212, 191, 0.22) !important;
            border: 1px solid rgba(94, 234, 212, 0.55) !important;
            color: #FFFFFF !important; border-radius: 10px !important; font-weight: 600 !important;
        }
        .main-banner {
            background: linear-gradient(135deg, #042F2E 0%, #0F766E 55%, #0891B2 100%);
            padding: 1.4rem 1.8rem; border-radius: 16px; color: white; margin-bottom: 1rem;
            box-shadow: 0 8px 20px rgba(15, 118, 110, 0.22);
        }
        .hero-badge {
            display: inline-block; background: rgba(255,255,255,0.18); padding: 3px 12px;
            border-radius: 999px; font-size: 11px; font-weight: 700; letter-spacing: 0.5px;
            text-transform: uppercase; margin-bottom: 6px;
        }
        .main-banner h1 { margin: 0; font-size: 1.65rem; font-weight: 800; }
        .main-banner p { margin: 0.3rem 0 0 0; opacity: 0.94; font-size: 0.93rem; }
        .guide-box {
            background: #FFFFFF; border: 1.5px solid #5EEAD4; border-left: 6px solid #0D9488;
            padding: 16px 20px; border-radius: 12px; margin-top: 16px;
            box-shadow: 0 4px 12px rgba(13, 148, 136, 0.08);
        }
        .soal-header {
            background: #FFFFFF; border: 1px solid #99F6E4; border-left: 5px solid #0891B2;
            padding: 0.85rem 1.1rem; border-radius: 10px; margin-bottom: 0.85rem;
        }
        div[data-testid="stMetric"] {
            background-color: #FFFFFF; border: 1px solid #99F6E4; padding: 8px 10px; border-radius: 10px;
        }
        div[data-testid="stMetricValue"] > div { font-size: 1.00rem !important; color: #0F766E !important; }
        div[data-testid="stMetricLabel"] > div { font-size: 0.82rem !important; }
        div.stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #0F766E 0%, #0891B2 100%) !important;
            border: none !important; color: white !important; font-weight: 700 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # Inisialisasi State
    if "tutorial_initialized" not in st.session_state:
        st.session_state["tutorial_initialized"] = True
        st.session_state["show_tutorial"] = True
    st.session_state.setdefault("show_tutorial", False)
    st.session_state.setdefault("tutorial_step", 1)
    st.session_state.setdefault("random_seed", 42)
    st.session_state.setdefault("uploader_key", 0)
    st.session_state.setdefault("selesai_analisis", False)
    st.session_state.setdefault("keluar_web", False)

    LANGKAH_LIST = [
        "📂 1. Input Data Soal",
        "📚 2. Panduan Teori, Animasi & Coding",
        "📊 3. Tabel Rekap & Ekspor CSV",
        "📌 4. Detail Perhitungan & Animasi Penampang",
    ]
    st.session_state.setdefault("menu_aktif", LANGKAH_LIST[0])

    # Callback Navigasi Aman
    def pindah_langkah(langkah_tujuan):
        st.session_state["show_tutorial"] = False
        st.session_state["menu_aktif"] = langkah_tujuan
        st.session_state["selesai_analisis"] = False

    def kembali_ke_input_csv_baru():
        st.session_state["show_tutorial"] = False
        st.session_state["uploader_key"] += 1
        st.session_state["df_soal"] = None
        st.session_state["nama_file_aktif"] = ""
        st.session_state["pilihan_rumus_terpilih"] = None
        st.session_state["selesai_analisis"] = False
        st.session_state["menu_aktif"] = LANGKAH_LIST[0]

    # --- LAYAR JIKA USER MEMILIH KELUAR DARI WEB ---
    if st.session_state["keluar_web"]:
        st.markdown(
            """
            <div class="main-banner" style="text-align:center; padding: 3rem 2rem; margin-top: 2rem;">
                <div class="hero-badge">🏁 Sesi Selesai</div>
                <h1>👋 Anda Telah Keluar dari Program Hidrolika</h1>
                <p>🙏 Terimakasih telah menggunakan program hidrolika saluran terbuka ini. Anda dapat menutup tab browser ini sekarang.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        col_c1, col_c2, col_c3 = st.columns([1.2, 1, 1.2])
        with col_c2:
            if st.button("🔄 Masuk Kembali ke Program", type="primary", use_container_width=True):
                st.session_state["keluar_web"] = False
                st.session_state["selesai_analisis"] = False
                st.session_state["menu_aktif"] = LANGKAH_LIST[0]
                st.rerun()
        return

    # Muat file default jika ada saat pertama kali buka
    default_csv = "Soal_Hidrolika_Bismillah.csv"
    if "df_soal" not in st.session_state and os.path.exists(default_csv):
        try:
            st.session_state["df_soal"] = pd.read_csv(default_csv)
            st.session_state["nama_file_aktif"] = default_csv
        except Exception:
            pass

    # --- SIDEBAR KIRI ---
    with st.sidebar:
        st.markdown("### 🌊 AquaFlow Hidrolika")
        st.caption("⚙️ Analisis Saluran Terbuka & Re-Desain")

        if st.session_state.get("df_soal") is not None:
            st.markdown(
                f"""
                <div style="background: rgba(20, 184, 166, 0.24); border: 1px solid #2DD4BF;
                            padding: 11px 13px; border-radius: 10px; font-size: 12.5px; margin-bottom: 12px;">
                    <div style="font-weight: 700; color: #5EEAD4 !important;">✅ Dataset Soal Aktif</div>
                    <div style="margin-top: 4px;">📄 <b>{len(st.session_state['df_soal'])} Soal</b> dari <code>{st.session_state.get('nama_file_aktif')}</code></div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div style="background: rgba(20, 184, 166, 0.16); border: 1px dashed #5EEAD4;
                            padding: 11px 13px; border-radius: 10px; font-size: 12.5px; margin-bottom: 12px;">
                    <div style="font-weight: 700; color: #99F6E4 !important;">⏳ Menunggu Input Soal</div>
                    <div style="margin-top: 4px;">📂 Unggah file CSV atau klik <b>✨ Muat Soal Demo</b> di Langkah 1.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        if st.button("📖 Panduan Penggunaan", use_container_width=True):
            st.session_state["tutorial_step"] = 1
            st.session_state["show_tutorial"] = True
            st.rerun()

        st.markdown("---")
        st.markdown(
            """
            **🚦 Warna Animasi Aliran:**
            - 🟢 **Toska:** Subkritis `Fr < 0.98`
            - 🟡 **Kuning:** Kritis `0.98 – 1.00`
            - 🔴 **Merah:** Superkritis `Fr > 1.00`
            """
        )

    # Tampilkan Pop-Up Panduan jika show_tutorial aktif
    if st.session_state.get("show_tutorial", False):
        show_tutorial_dialog()

    # --- HEADER BANNER ---
    st.markdown(
        """
        <div class="main-banner">
            <div class="hero-badge">🌊 Hydraulics Engineering</div>
            <h1>🌊 PROGRAM PERHITUNGAN HIDROLIKA SALURAN TERBUKA</h1>
            <p>📐 Analisis Geometri Penampang, ⚡ Kecepatan Aliran (Manning, Strickler, Chezy, Korelasi), 🚦 Evaluasi Froude &amp; 🛠️ Re-Desain Otomatis</p>
            <p>Made by Salman and Abiyan</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # --- NAVIGASI LANGKAH TERKONTROL ---
    menu = st.radio(
        "Tahapan Penggunaan:",
        options=LANGKAH_LIST,
        horizontal=True,
        key="menu_aktif",
        on_change=lambda: st.session_state.update({"show_tutorial": False}),
        label_visibility="collapsed",
    )
    st.markdown("---")

    df = st.session_state.get("df_soal")
    nama_file_aktif = st.session_state.get("nama_file_aktif", "soal.csv")
    opsi_rumus = {
        "1": "1️⃣ Manning (Menggunakan Koefisien n)",
        "2": "2️⃣ Strickler (Menggunakan Koefisien ks)",
        "3": "3️⃣ Chezy (Menggunakan Koefisien C)",
        "4": "4️⃣ Korelasi (Gabungan & Konversi Otomatis)",
        "5": "5️⃣ Acak / Random Per Soal",
    }

    # ==========================================================================
    # LANGKAH 1: INPUT DATA SOAL
    # ==========================================================================
    if menu == LANGKAH_LIST[0]:
        st.subheader("📂 Langkah 1: Masukkan atau Unggah Data Soal")
        st.write("📥 Unggah file CSV soal Anda, unduh template CSV standar, atau gunakan **✨ Soal Demo** untuk langsung mencoba.")

        c1, c2 = st.columns(2)
        with c1:
            st.download_button(
                "📥 Unduh Template CSV Soal (.csv)",
                data=get_demo_soal().to_csv(index=False).encode("utf-8"),
                file_name="Template_Soal_Hidrolika.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with c2:
            if st.button("✨ Muat Soal Demo (4 Contoh Soal)", type="primary", use_container_width=True):
                st.session_state["show_tutorial"] = False
                st.session_state["df_soal"] = get_demo_soal()
                st.session_state["nama_file_aktif"] = "Dataset_Demo_Hidrolika.csv"
                st.session_state["pilihan_rumus_terpilih"] = None
                st.rerun()

        uploaded = st.file_uploader(
            "📤 Unggah File CSV Soal Hidrolika",
            type=["csv"],
            key=f"csv_uploader_{st.session_state['uploader_key']}",
            on_change=lambda: st.session_state.update({"show_tutorial": False}),
        )
        if uploaded is not None:
            try:
                uploaded.seek(0)
                st.session_state["df_soal"] = pd.read_csv(uploaded)
                st.session_state["nama_file_aktif"] = uploaded.name
                st.session_state["pilihan_rumus_terpilih"] = None
                df = st.session_state["df_soal"]
            except Exception as e:
                st.error(f"❌ Gagal membaca file CSV: {e}")

        with st.expander("❓ Penjelasan Kolom CSV untuk Pengguna Baru"):
            st.markdown(
                "- 🏷️ **`ID_Soal` & `Deskripsi_Tugas`**: Kode dan keterangan singkat soal.\n"
                "- 📐 **`Kategori_Saluran`**: Bentuk penampang (`Segiempat`, `Trapesium`, atau `Lingkaran`).\n"
                "- 🎯 **`Tipe_Perhitungan`**: Target yang dicari (`hitung_yn`, `hitung_q`, `hitung_s0`, atau `desain`).\n"
                "- 🌊 **`Debit_Q_m3s`, `Kedalaman_yn_m`, `Kemiringan_S0`**: Parameter aliran utama ($Q$, $y_n$, $S_0$).\n"
                "- 📏 **`Lebar_b_m`, `Kemiringan_Tebing_z`, `Diameter_Pipa_m`**: Dimensi penampang ($b$, $z$, $D$).\n"
                "- 🧱 **`Manning_n`, `Strickler_ks`, `Chezy_C`**: Koefisien kekasaran dinding ($n$, $k_s$, $C$)."
            )

        if df is not None:
            st.success(f"✅ Data siap! Terbaca **{len(df)} soal** dari `{st.session_state.get('nama_file_aktif')}`.")
            st.dataframe(df, use_container_width=True, hide_index=True)

            st.markdown(
                """
                <div class="guide-box">
                    <b>🧭 Mau ke mana setelah ini?</b><br>
                    ✅ Data soal Anda sudah masuk. Pilih langkah lanjutan di bawah ini:
                </div>
                """,
                unsafe_allow_html=True,
            )
            b1, b2 = st.columns(2)
            with b1:
                st.button(
                    "➡️ Lanjut ke Langkah 2: Panduan Teori & Animasi",
                    type="primary",
                    use_container_width=True,
                    on_click=pindah_langkah,
                    args=(LANGKAH_LIST[1],),
                )
            with b2:
                st.button(
                    "⚡ Langsung ke Langkah 3: Lihat Tabel Rekap CSV",
                    use_container_width=True,
                    on_click=pindah_langkah,
                    args=(LANGKAH_LIST[2],),
                )
        else:
            st.info("👆 Silakan unggah file CSV baru Anda di atas atau klik tombol **✨ Muat Soal Demo**.")

    # ==========================================================================
    # LANGKAH 2: PANDUAN TEORI, PENJELASAN ANIMASI & PANDUAN CODING
    # ==========================================================================
    elif menu == LANGKAH_LIST[1]:
        st.subheader("📖 Panduan Lengkap Teori Hidrolika, Animasi & Struktur Coding")
        t_awam, t_rumus, t_code, t_faq = st.tabs(
            [
                "⚡ 1. Penjelasan Awam & Animasi",
                "📐 2. Rumus Matematis & Satuan",
                "💻 3. Panduan Coding & Algoritma",
                "❓ 4. Tanya-Jawab Hidrolika",
            ]
        )

        with t_awam:
            st.markdown(
                """
                #### 🏞️ Mengenal Bentuk Penampang Saluran (Analogi Sederhana)
                - 🏢 **Segiempat:** Parit beton pinggir jalan perkotaan (lahannya sempit dan tegak lurus).
                - 🌾 **Trapesium:** Saluran irigasi sawah (dinding miring $z$ agar tanah tidak longsor).
                - 🚇 **Lingkaran (Pipa):** Gorong-gorong bawah jalan raya (dibuat bulat agar kuat menahan beban).

                #### 🌊 Batas Aman Kecepatan Air ($V$)
                - 🐢 **Terlalu Lambat (`< 0.6 m/s`):** Lumpur mengendap, membuat saluran cepat dangkal/mampet.
                - ✅ **Ideal & Aman (`0.6 – 3.0 m/s`):** Air mengalir lancar tanpa endapan maupun pengikisan.
                - 💨 **Terlalu Cepat (`> 3.0 m/s`):** Air merusak & mengikis dinding beton/tanah (*erosi*).

                #### 🚦 Sifat Aliran (Arti Warna & Gelombang Animasi)
                - 🟢 **Subkritis (Toska/Biru):** Air tenang & aman (seperti sungai di dataran rendah).
                - 🟡 **Kritis (Kuning):** Air transisi dengan riak gelombang sedang.
                - 🔴 **Superkritis (Merah):** Air meluncur deras seperti perosotan air (**BAHAYA!** Otomatis di-redesain oleh program).
                """
            )
        with t_rumus:
            st.markdown(
                """
                #### 1. Rumus Kecepatan Aliran ($V$) & Debit ($Q$)
                - 🌊 **Manning:** $V = \\frac{1}{n} \\cdot R^{2/3} \\cdot S_0^{1/2}$
                - 🌊 **Strickler:** $V = k_s \\cdot R^{2/3} \\cdot S_0^{1/2}$
                - 🌊 **Chezy:** $V = C \\cdot \\sqrt{R \\cdot S_0}$
                - 💧 **Debit Aliran:** $Q = A \\cdot V$

                #### 2. Rumus Geometri Penampang ($A, P, R, B$)
                - 🏢 **Segiempat:** $A = b \\cdot y$, &nbsp; $P = b + 2y$, &nbsp; $B = b$
                - 🌾 **Trapesium:** $A = (b + zy)y$, &nbsp; $P = b + 2y\\sqrt{1 + z^2}$, &nbsp; $B = b + 2zy$
                - 🚇 **Lingkaran:** $\\alpha = 2\\arccos\\left(\\frac{r-y}{r}\\right)$, &nbsp; $A = \\frac{(\\alpha - \\sin\\alpha)D^2}{8}$, &nbsp; $P = \\alpha r$
                - 📏 **Jari-Jari Hidrolis:** $R = \\frac{A}{P}$

                #### 3. Angka Froude ($Fr$) & Evaluasi Rezim
                $$Fr = \\frac{V}{\\sqrt{g \\cdot D_h}}, \\quad \\text{dengan } D_h = \\frac{A}{B} \\text{ dan } g = 9{,}81\\text{ m/s}^2$$

                #### 🔣 Keterangan Simbol & Satuan
                | Simbol | Nama Parameter | Satuan |
                | :--- | :--- | :--- |
                | 💧 $Q$ | Debit aliran air | $\\text{m}^3/\\text{s}$ |
                | ⚡ $V$ | Kecepatan rata-rata aliran | $\\text{m/s}$ |
                | 📏 $y_n$ | Kedalaman normal air | $\\text{m}$ |
                | 📐 $b$ | Lebar dasar saluran | $\\text{m}$ |
                | ⛰️ $z$ | Kemiringan dinding/tebing ($1\\text{V} : z\\text{H}$) | Tanpa satuan |
                | 🚇 $D$ | Diameter dalam pipa lingkaran | $\\text{m}$ |
                | 🗺️ $A, P, R, B$ | Luas basah ($\\text{m}^2$), Keliling basah ($\\text{m}$), Jari-jari hidrolis ($\\text{m}$), Lebar permukaan ($\\text{m}$) | $\\text{m}^2$ / $\\text{m}$ |
                | 📉 $S_0$ | Kemiringan memanjang dasar saluran | Desimal (tanpa satuan) |
                | 🧱 $n, k_s, C$ | Koefisien Manning, Strickler ($\\text{m}^{1/3}/\\text{s}$), dan Chezy ($\\text{m}^{1/2}/\\text{s}$) | Sesuai rumus |
                """
            )
        with t_code:
            st.markdown(
                """
                #### 🧩 Arsitektur Kode Python (`Alprokom Hidrolika 2.py`)
                1. 📥 **Modul Pengolahan Data (`pandas` & `_ambil_float`):** Membaca file CSV dan menangani sel kosong secara aman.
                2. 📐 **Modul Komputasi Geometri (`hitung_geometri`):** Menghitung $A, P, R, B$ secara otomatis untuk Segiempat, Trapesium, dan Lingkaran.
                3. 🔍 **Metode Numerik Bisection (`cari_kedalaman_normal`):** Menyempitkan rentang kedalaman $[y_{\\min}, y_{\\max}]$ hingga selisih $|Q_{\\text{hitung}} - Q_{\\text{target}}| < 0{,}0001\\text{ m}^3/\\text{s}$.
                4. 🛠️ **Modul Re-Desain Otomatis (`modul_redesain_superkritis`):** Aktif otomatis saat $Fr > 1{,}00$, melandaikan $S_0$ bertahap ($\\times 0{,}90$) ke penampang efisien hingga $Fr \\le 1{,}00$.
                5. 🎨 **Animasi Canvas HTML5 (`render_animasi_saluran`):** Merender partikel aliran bergerak menggunakan `requestAnimationFrame()` sesuai nilai $V$ dan status $Fr$.
                """
            )
        with t_faq:
            st.markdown(
                """
                - 🤔 **Kenapa Bentuk Penampang Berbeda-beda?** Segiempat hemat tempat di perkotaan; Trapesium stabil untuk tanah/irigasi; Lingkaran ideal untuk gorong-gorong bawah tanah.
                - ⚠️ **Mengapa Aliran Superkritis ($Fr > 1.00$) Harus Di-Redesain?** Karena aliran superkritis sangat deras dan dangkal, berpotensi menimbulkan loncatan air liar (*hydraulic jump*) dan mengikis dinding saluran.
                - 🛠️ **Bagaimana Re-Desain Dilakukan?** Kemiringan $S_0$ dilandaikan dan dimensi diubah ke bentuk penampang efisien secara berulang (*iteratif*) sampai Angka Froude kembali aman ($Fr \\le 1.00$).
                """
            )

        st.markdown(
            """
            <div class="guide-box">
                <b>🧭 Langkah Berikutnya:</b><br>
                📊 Sekarang mari lihat rangkuman hasil seluruh soal dalam bentuk tabel rekap dan file CSV siap unduh.
            </div>
            """,
            unsafe_allow_html=True,
        )
        n1, n2 = st.columns([1, 2])
        with n1:
            st.button("⬅️ Kembali ke Langkah 1", use_container_width=True, on_click=pindah_langkah, args=(LANGKAH_LIST[0],))
        with n2:
            st.button("➡️ Lanjut ke Langkah 3: Tabel Rekap & Ekspor CSV", type="primary", use_container_width=True, on_click=pindah_langkah, args=(LANGKAH_LIST[2],))

    # ==========================================================================
    # LANGKAH 3: TABEL REKAP & EKSPOR CSV
    # ==========================================================================
    elif menu == LANGKAH_LIST[2]:
        st.subheader("📊 Langkah 3: Tabel Rekap & Ekspor CSV")
        if df is None:
            st.warning("⚠️ Belum ada data soal. Silakan kembali ke Langkah 1 untuk mengunggah CSV atau memuat Soal Demo.")
            st.button("⬅️ Kembali ke Langkah 1: Input Data Soal", type="primary", on_click=pindah_langkah, args=(LANGKAH_LIST[0],))
        else:
            kode_rumus = st.session_state.get("pilihan_rumus_terpilih") or "1"
            hasil_rekap = proses_semua_soal(df, kode_rumus, st.session_state["random_seed"])
            st.info(f"🧮 Rumus aktif pada tabel rekap: **{opsi_rumus[kode_rumus]}** (dapat diubah pada Langkah 4).")

            k1, k2, k3, k4 = st.columns(4)
            k1.metric("📄 Total Soal Diproses", f"{len(hasil_rekap)} Soal")
            k2.metric("🟢 Aliran Subkritis", f"{sum(1 for h in hasil_rekap if h['Fr'] < 0.98)} Soal")
            k3.metric("🟡 Aliran Kritis", f"{sum(1 for h in hasil_rekap if 0.98 <= h['Fr'] <= 1.02)} Soal")
            k4.metric("🔴 Superkritis (Re-Desain)", f"{sum(1 for h in hasil_rekap if h['Fr'] > 1.02)} Soal")

            df_rekap = pd.DataFrame([
                {
                    "No": h["no"], "ID_Soal": h["id_soal"], "Deskripsi": h["ket"], "Kategori": h["kategori"],
                    "Tipe": h["tipe"], "Rumus": h["rumus"], "yn (m)": round(h["yn"], 4),
                    "b (m)": round(h["b"], 4), "Q (m3/s)": round(h["Q"], 4), "S0": round(h["S0"], 4),
                    "A (m2)": round(h["A"], 4), "P (m)": round(h["P"], 4), "R (m)": round(h["R"], 4),
                    "V (m/s)": round(h["V"], 4), "Fr": round(h["Fr"], 4),
                    "Rezim_Aliran": h["rezim"], "Status_Kecepatan": h["status_v"], "Efisiensi": h["status_efisiensi"],
                }
                for h in hasil_rekap
            ])
            st.dataframe(df_rekap, use_container_width=True, hide_index=True)
            st.download_button(
                "📥 Unduh Hasil Perhitungan (.csv)",
                data=df_rekap.to_csv(index=False).encode("utf-8"),
                file_name=f"hasil_hidrolika_{nama_file_aktif}",
                mime="text/csv",
            )

            st.markdown(
                """
                <div class="guide-box">
                    <b>🧭 Langkah Terakhir:</b><br>
                    📌 Klik tombol di bawah untuk memilih rumus kecepatan dan melihat detail hitungan serta animasi penampang saluran.
                </div>
                """,
                unsafe_allow_html=True,
            )
            n1, n2 = st.columns([1, 2])
            with n1:
                st.button("⬅️ Kembali ke Langkah 2", use_container_width=True, on_click=pindah_langkah, args=(LANGKAH_LIST[1],))
            with n2:
                st.button("➡️ Lanjut ke Langkah 4: Detail & Animasi Penampang", type="primary", use_container_width=True, on_click=pindah_langkah, args=(LANGKAH_LIST[3],))

    # ==========================================================================
    # LANGKAH 4: DETAIL PERHITUNGAN, ANIMASI PENAMPANG & PILIHAN AKHIR
    # ==========================================================================
    elif menu == LANGKAH_LIST[3]:
        st.subheader("📌 Langkah 4: Detail Perhitungan & Animasi Penampang")
        if df is None:
            st.warning("⚠️ Belum ada data soal. Silakan masukkan data soal terlebih dahulu di Langkah 1.")
            st.button("⬅️ Kembali ke Langkah 1: Input Data Soal", type="primary", on_click=pindah_langkah, args=(LANGKAH_LIST[0],))
            return

        pilihan_aktif = st.session_state.get("pilihan_rumus_terpilih")
        col_r1, col_r2 = st.columns([1.4, 1.0])
        with col_r1:
            pilihan_baru = st.selectbox(
                "🧮 Pilih Metode Rumus Kecepatan untuk Menampilkan Detail & Animasi:",
                options=list(opsi_rumus.keys()),
                index=list(opsi_rumus.keys()).index(pilihan_aktif) if pilihan_aktif in opsi_rumus else None,
                format_func=lambda k: opsi_rumus[k],
                placeholder="-- Klik di sini untuk memilih rumus kecepatan --",
                on_change=lambda: st.session_state.update({"show_tutorial": False}),
            )

        if pilihan_baru != pilihan_aktif:
            st.session_state["pilihan_rumus_terpilih"] = pilihan_baru
            st.session_state["selesai_analisis"] = False
            st.rerun()

        if pilihan_baru is None:
            st.info("👆 Silakan pilih salah satu **Metode Rumus Kecepatan** di atas agar detail hasil dan animasi penampang muncul.")
            return

        if pilihan_baru == "5" and st.button("🎲 Acak Ulang Rumus Tiap Soal"):
            st.session_state["show_tutorial"] = False
            st.session_state["random_seed"] = random.randint(1, 999999)
            st.rerun()

        hasil_detail = proses_semua_soal(df, pilihan_baru, st.session_state["random_seed"])
        with col_r2:
            opsi_soal = ["Semua Soal"] + [f"{h['no']}. {h['id_soal']} — {h['kategori']}" for h in hasil_detail]
            filter_soal = st.selectbox(
                "🔍 Filter Tampilan Soal:",
                options=opsi_soal,
                on_change=lambda: st.session_state.update({"show_tutorial": False}),
            )

        st.markdown("---")
        for h in hasil_detail:
            if filter_soal != "Semua Soal" and filter_soal != f"{h['no']}. {h['id_soal']} — {h['kategori']}":
                continue

            st.markdown(
                f"""
                <div class="soal-header">
                    <strong>📌 [Nomor {h['no']} / Kode: {h['id_soal']}]</strong> {h['ket']}<br>
                    <small>📐 <b>Penampang:</b> {h['kategori']} &nbsp;|&nbsp; 🎯 <b>Tipe:</b> {h['tipe']} &nbsp;|&nbsp; 🧮 <b>Rumus Aktif:</b> {h['rumus']}</small>
                </div>
                """,
                unsafe_allow_html=True,
            )

            col_kiri, col_kanan = st.columns([1.25, 1.0])
            with col_kiri:
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("📏 Kedalaman (yn)", f"{h['yn']:.4f} m")
                m2.metric("📐 Lebar Dasar (b)", f"{h['b']:.4f} m")
                m3.metric("💧 Debit Air (Q)", f"{h['Q']:.4f} m³/s")
                m4.metric("📉 Kemiringan (S0)", f"{h['S0']:.4f}")

                m5, m6, m7, m8 = st.columns(4)
                m5.metric("🗺️ Luas (A)", f"{h['A']:.4f} m²")
                m6.metric("〰️ Keliling (P)", f"{h['P']:.4f} m")
                m7.metric("⭕ Jari-jari (R)", f"{h['R']:.4f} m")
                m8.metric("⚡ Kecepatan (V)", f"{h['V']:.4f} m/s")

                st.caption(
                    f"🔍 **Evaluasi Efisiensi:** {h['status_efisiensi']}  |  "
                    f"🔗 **Korelasi Koefisien:** `n = {h['n_kor']:.4f}` · `ks = {h['ks_kor']:.4f}` · `C = {h['C_kor']:.4f}`"
                )
                if h["Fr"] < 0.98:
                    st.success(f"🌊 **Rezim Aliran:** {h['rezim']} (Fr = {h['Fr']:.4f}) — ⚡ {h['status_v']}")
                elif h["Fr"] <= 1.02:
                    st.warning(f"🌊 **Rezim Aliran:** {h['rezim']} (Fr = {h['Fr']:.4f}) — ⚡ {h['status_v']}")
                else:
                    st.error(f"🌊 **Rezim Aliran:** {h['rezim']} (Fr = {h['Fr']:.4f}) — ⚡ {h['status_v']}")

            with col_kanan:
                render_animasi_saluran(h["kategori"], h["b"], h["yn"], h["z"], h["D_pipe"], h["V"], h["Fr"], judul=f"Penampang {h['id_soal']}")

            if h["redesain"] is not None:
                rd = h["redesain"]
                with st.expander(f"⚠️ ALIRAN SUPERKRITIS TERDETEKSI (Fr = {h['Fr']:.4f} > 1.00) — Lihat Hasil Re-Desain Otomatis", expanded=True):
                    st.info(
                        f"🛠️ **Re-Desain Penampang Efisien ({rd['kategori_baru']})** — "
                        f"Iterasi: {rd['iterasi']}x | Kemiringan diturunkan dari `{rd['S0_lama']:.4f}` menjadi `{rd['S0_efisien']:.4f}`"
                    )
                    r1, r2, r3, r4, r5 = st.columns(5)
                    r1.metric("📏 yn Baru", f"{rd['yn_baru']:.4f} m")
                    r2.metric("📐 b Baru", f"{rd['b_baru']:.4f} m")
                    r3.metric("⛰️ z Baru", f"{rd['z_baru']:.4f}")
                    r4.metric("⚡ Kecepatan Baru", f"{rd['V_baru']:.4f} m/s")
                    r5.metric("🟢 Fr Baru (Aman)", f"{rd['Fr_baru']:.4f}")
                    st.caption(
                        f"🔗 **Korelasi Koefisien Baru:** `n = {rd['n_kor']:.4f}` | `ks = {rd['ks_kor']:.4f}` | `C = {rd['C_kor']:.4f}`"
                    )

            st.divider()

        # ======================================================================
        # PERTANYAAN AKHIR SESUDAH DETAIL PERHITUNGAN & ANIMASI PENAMPANG
        # ======================================================================
        st.markdown(
            """
            <div class="guide-box">
                <h4 style="margin:0 0 6px 0; color:#042F2E;">🏁 Selesai Melihat Detail &amp; Animasi Penampang</h4>
                <p style="margin:0; font-size:14px;">❓ <b>Apakah Anda ingin memasukkan file CSV lain?</b></p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        p1, p2 = st.columns(2)
        with p1:
            st.button(
                "📂 Mau!",
                type="primary",
                use_container_width=True,
                on_click=kembali_ke_input_csv_baru,
            )
        with p2:
            if st.button("✅ Tidak Terimakasih", use_container_width=True):
                st.session_state["show_tutorial"] = False
                st.session_state["selesai_analisis"] = True
                st.rerun()

        if st.session_state["selesai_analisis"]:
            st.success("**Terimakasih telah menggunakan program hidrolika ini** 🙏")
            st.markdown("#### ❓ Masih tetap ingin berada di web ini?")
            k_iya, k_keluar = st.columns(2)
            with k_iya:
                if st.button("👍 Iya", type="primary", use_container_width=True):
                    st.session_state["show_tutorial"] = False
                    st.session_state["selesai_analisis"] = False
                    st.rerun()
            with k_keluar:
                if st.button("🚪 Tidak, Keluar", use_container_width=True):
                    st.session_state["show_tutorial"] = False
                    st.session_state["keluar_web"] = True
                    st.rerun()


if __name__ == "__main__":
    main()
