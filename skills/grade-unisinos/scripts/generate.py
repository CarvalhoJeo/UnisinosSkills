#!/usr/bin/env python3
"""Gera HTML com grades possíveis a partir de oferta de turmas (JSON)."""
import argparse
import hashlib
import json
import sys
from datetime import date

DIAS = ["Segunda", "Terca", "Quarta", "Quinta", "Sexta", "Sabado"]
DIAS_LABEL = {
    "Segunda": "Seg", "Terca": "Ter", "Quarta": "Qua",
    "Quinta": "Qui", "Sexta": "Sex", "Sabado": "Sáb",
}


def parse_time(s):
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def parse_date(s):
    return date.fromisoformat(s) if s else None


def overlap_time(a, b):
    return (
        parse_time(a["hora_inicio"]) < parse_time(b["hora_fim"])
        and parse_time(b["hora_inicio"]) < parse_time(a["hora_fim"])
    )


def overlap_date(a, b):
    da_i, da_f = parse_date(a["data_inicio"]), parse_date(a["data_fim"])
    db_i, db_f = parse_date(b["data_inicio"]), parse_date(b["data_fim"])
    if not da_i or not db_i:
        return True
    return da_i <= db_f and db_i <= da_f


def conflict(a, b):
    if a["dia"] != b["dia"]:
        return False
    if not overlap_time(a, b):
        return False
    if not overlap_date(a, b):
        return False
    return True


def compatible(a, b):
    if a["cadeira_codigo"] == b["cadeira_codigo"]:
        return False
    return not conflict(a, b)


def bron_kerbosch(R, P, X, neigh):
    if not P and not X:
        yield frozenset(R)
        return
    pool = P | X
    pivot = max(pool, key=lambda v: len(P & neigh[v]))
    for v in list(P - neigh[pivot]):
        yield from bron_kerbosch(R | {v}, P & neigh[v], X & neigh[v], neigh)
        P = P - {v}
        X = X | {v}


def enumerate_max_combos(turmas):
    n = len(turmas)
    neigh = {i: set() for i in range(n)}
    for i in range(n):
        for j in range(i + 1, n):
            if compatible(turmas[i], turmas[j]):
                neigh[i].add(j)
                neigh[j].add(i)
    return bron_kerbosch(set(), set(range(n)), set(), neigh)


def score(combo, turmas, current_sem, pending_codes):
    items = [turmas[i] for i in combo]
    cur = sum(1 for t in items if t["semestre"] == current_sem)
    pen = sum(1 for t in items if t["cadeira_codigo"] in pending_codes)
    cred = sum(t["creditos"] for t in items)
    return (cur, pen, cred)


def color_for(code):
    h = int(hashlib.md5(code.encode()).hexdigest(), 16) % 360
    return f"hsl({h}, 65%, 82%)"


MODALIDADES = {
    # modalidade: (classe css, ícone, texto curto, explicação)
    "Presencial": ("presencial", "🏫", "Presencial", "todos os encontros presenciais (obrigatórios)"),
    "Online (Teams)": ("online", "💻", "Online ao vivo", "aulas online no Teams, no horário da turma"),
    "EAD + Teams quinzenal": ("ead", "📅", "EAD · Teams a cada 15 dias", "atividades no Moodle + aula online no Teams a cada 15 dias"),
    "Sem info": ("seminfo", "❔", "Sem info", "o PDF não informa a modalidade"),
}


def mod_info(t):
    return MODALIDADES.get(t.get("modalidade") or "Sem info", ("seminfo", "❔", t.get("modalidade", "?"), t.get("info", "")))


def mod_chip(t):
    cls, ico, curto, expl = mod_info(t)
    return f"<span class='mod {cls}' title='{expl}'>{ico} {curto}</span>"


def resumo_modalidades(items):
    presenciais = sorted({t["dia"] for t in items if t.get("modalidade") == "Presencial"}, key=DIAS.index)
    remotas = [t for t in items if t.get("modalidade") in ("Online (Teams)", "EAD + Teams quinzenal")]
    txt = f"🏫 {len(presenciais)} noite(s) no campus"
    if presenciais:
        txt += " (" + ", ".join(DIAS_LABEL[d] for d in presenciais) + ")"
    if remotas:
        txt += f" · 💻/📅 {len(remotas)} cadeira(s) remota(s)"
    return txt


# Avaliação de dificuldade (opcional), preenchida via --dificuldade:
# {codigo: {"nivel": 1..5, "motivo": "..."}}. Só informa, nunca filtra.
DIFICULDADE = {}
DIF_LABEL = {1: "Leve", 2: "Tranquila", 3: "Média", 4: "Puxada", 5: "Muito difícil"}


def carregar_dificuldade(path):
    if path:
        with open(path, encoding="utf-8") as f:
            DIFICULDADE.update(json.load(f))


def dif_chip(code):
    d = DIFICULDADE.get(code)
    if not d:
        return ""
    n = int(d["nivel"])
    motivo = d.get("motivo", "").replace("'", "&#39;")
    return f"<span class='dif d{n}' title='{motivo}'>{'🔥' * max(n - 2, 0) or '🙂'} {DIF_LABEL.get(n, n)}</span>"


def carga_resumo(items):
    niveis = [int(DIFICULDADE[t["cadeira_codigo"]]["nivel"]) for t in items if t["cadeira_codigo"] in DIFICULDADE]
    if not niveis:
        return ""
    pesadas = [t["cadeira_nome"] for t in items
               if int(DIFICULDADE.get(t["cadeira_codigo"], {}).get("nivel", 0)) >= 4]
    pontos = sum(niveis)
    rot = "leve" if pontos <= 10 else "moderada" if pontos <= 15 else "pesada"
    txt = f"🧠 Carga estimada: <b>{rot}</b> ({pontos} pts)"
    if pesadas:
        txt += " · atenção: " + ", ".join(pesadas)
    return f"<div class='carga {rot}'>{txt}</div>"


def status_dias(items):
    """Por dia: 'presencial' (vai ao campus), 'remoto' (só aula remota), 'livre'."""
    st = {}
    for d in DIAS:
        ts = [t for t in items if t["dia"] == d]
        if any(t.get("modalidade") in ("Presencial", "Sem info", None) for t in ts):
            st[d] = "presencial"
        elif ts:
            st[d] = "remoto"
        else:
            st[d] = "livre"
    return st


PREF_OPCOES = [
    ("", "Indiferente"),
    ("nao-campus", "Sem ir ao campus (remoto ou livre)"),
    ("remoto", "Com aula remota"),
    ("livre", "Livre (sem aula)"),
]


def controles_html():
    """Painel de preferências por dia + JS que reordena/filtra as grades no navegador."""
    linhas = []
    for d in DIAS[:5]:
        opts = "".join(f"<option value='{v}'>{t}</option>" for v, t in PREF_OPCOES)
        linhas.append(f"<label><span>{DIAS_LABEL[d]}</span><select data-dia='{d}'>{opts}</select></label>")
    return f"""
<section class='prefs' id='prefs'>
  <h2>🎛️ Preferências</h2>
  <div class='atalhos'>
    <button data-preset='Segunda'>Priorizar remoto na segunda</button>
    <button data-preset='Sexta'>Priorizar remoto na sexta</button>
    <button data-preset='Segunda,Sexta'>Priorizar remoto na segunda e sexta</button>
    <button data-preset=''>Limpar</button>
  </div>
  <div class='dias'>{''.join(linhas)}</div>
  <label class='chk'><input type='checkbox' id='so-atende'> Mostrar só as grades que atendem tudo</label>
  <label class='chk'><input type='checkbox' id='menos-noites'> Desempatar por menos noites no campus</label>
  <p class='prefinfo' id='prefinfo'></p>
</section>
<script>
(function() {{
  const sels = [...document.querySelectorAll('#prefs select')];
  const ok = (st, pref) => !pref || (pref === 'nao-campus' ? st !== 'presencial' : st === pref);
  function aplicar() {{
    const prefs = Object.fromEntries(sels.map(s => [s.dataset.dia, s.value]));
    const ativos = Object.values(prefs).filter(Boolean).length;
    const so = document.getElementById('so-atende').checked;
    const noites = document.getElementById('menos-noites').checked;
    let total = 0, atende = 0;
    const conts = new Set([...document.querySelectorAll('section.grade')].map(g => g.parentElement));
    conts.forEach(c => {{
      const gs = [...c.querySelectorAll(':scope > section.grade')];
      gs.forEach(g => {{
        const st = JSON.parse(g.dataset.dias);
        const hits = Object.entries(prefs).filter(([d, p]) => p && ok(st[d], p)).length;
        g.dataset.hits = hits;
        const full = hits === ativos;
        g.classList.toggle('match', ativos > 0 && full);
        g.style.display = (so && ativos && !full) ? 'none' : '';
        const tag = g.querySelector('.preftag');
        tag.textContent = ativos ? (full ? '✓ atende às preferências' : `${{hits}}/${{ativos}} preferências`) : '';
        total++; if (full) atende++;
      }});
      gs.sort((a, b) => (b.dataset.hits - a.dataset.hits)
        || (noites ? a.dataset.noites - b.dataset.noites : 0)
        || (a.dataset.ordem - b.dataset.ordem));
      gs.forEach(g => c.appendChild(g));
      const sec = c.closest('[id^=s]');
      const cnt = sec && sec.querySelector('.secao .vis');
      if (cnt) cnt.textContent = ativos ? ` · ${{gs.filter(g => g.classList.contains('match')).length}} atendem` : '';
    }});
    document.getElementById('prefinfo').textContent = ativos
      ? `${{atende}} de ${{total}} grades atendem a todas as preferências.` + (atende ? '' : ' Nenhuma atende tudo: as mais próximas aparecem primeiro.')
      : 'Escolha preferências por dia para reordenar as grades.';
  }}
  sels.forEach(s => s.addEventListener('change', aplicar));
  document.querySelectorAll('#prefs input').forEach(i => i.addEventListener('change', aplicar));
  document.querySelectorAll('#prefs button').forEach(b => b.addEventListener('click', () => {{
    const dias = b.dataset.preset ? b.dataset.preset.split(',') : [];
    sels.forEach(s => s.value = dias.includes(s.dataset.dia) ? 'nao-campus' : '');
    aplicar();
  }}));
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", aplicar) : aplicar();
}})();
</script>"""


def half_label(t, sem_start=None):
    di, df = parse_date(t["data_inicio"]), parse_date(t["data_fim"])
    if not di or not df:
        return ""
    if di == df:
        return f"<small>{di.strftime('%d/%m')}</small>"
    duration = (df - di).days
    if duration < 80:
        primeira = (sem_start is not None and di <= sem_start) or (sem_start is None and di.month in (2, 3, 8))
        rng = f"{di.strftime('%d/%m')}–{df.strftime('%d/%m')}"
        return f"<small>{'1ª' if primeira else '2ª'} metade ({rng})</small>"
    return ""


CSS = """
  body { font-family: -apple-system, system-ui, sans-serif; margin: 24px; background: #f7f7f8; color: #111; }
  header { margin-bottom: 28px; }
  h1 { margin: 0 0 6px; font-size: 24px; }
  header p { color: #555; margin: 0; }
  .grade { background: #fff; border: 1px solid #e3e3e6; border-radius: 10px; padding: 18px 20px; margin-bottom: 24px; box-shadow: 0 1px 2px rgba(0,0,0,0.03); }
  .grade h2 { margin: 0 0 4px; font-size: 18px; }
  .score { color: #666; font-size: 13px; margin-bottom: 12px; }
  .badges { list-style: none; padding: 0; display: flex; flex-wrap: wrap; gap: 6px; margin: 6px 0 16px; }
  .badges li { padding: 4px 10px; border-radius: 14px; font-size: 12px; line-height: 1.4; }
  .badges li.atual { background: #d1f0d6; color: #19501f; }
  .badges li.pendente { background: #fbe6a2; color: #5b410a; }
  .mod { display: inline-block; font-size: 11px; font-weight: 600; padding: 1px 7px; border-radius: 9px; margin-left: 4px; white-space: nowrap; }
  .mod.presencial { background: #dbe7ff; color: #1d3f8f; }
  .mod.online { background: #e3d7ff; color: #4b2a99; }
  .mod.ead { background: #ffe0c2; color: #8a3d00; border: 1px dashed #c9661a; }
  .mod.seminfo { background: #eee; color: #666; }
  .slot .mod { margin: 3px 0 0; display: inline-block; }
  .slot.remota { border: 2px dashed rgba(0,0,0,0.35); }
  .modres { font-size: 13px; margin: -6px 0 10px; color: #333; }
  .legenda { margin-top: 8px; font-size: 13px; }
  .prefs { background: #fff; border: 2px solid #4a6cf7; border-radius: 10px; padding: 14px 20px; margin: 0 0 24px; }
  .prefs h2 { margin: 0 0 10px; font-size: 18px; }
  .prefs .atalhos { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
  .prefs button { border: 1px solid #4a6cf7; background: #eef1ff; color: #1d3f8f; border-radius: 16px; padding: 6px 12px; cursor: pointer; font-size: 13px; }
  .prefs button:hover { background: #4a6cf7; color: #fff; }
  .prefs .dias { display: flex; flex-wrap: wrap; gap: 10px 18px; margin-bottom: 10px; }
  .prefs .dias label { display: flex; align-items: center; gap: 6px; font-size: 13px; }
  .prefs .dias span { font-weight: 600; width: 28px; }
  .prefs .chk { display: block; font-size: 13px; margin: 4px 0; }
  .prefinfo { font-size: 13px; color: #1d3f8f; margin: 8px 0 0; font-weight: 600; }
  .grade.match { border: 2px solid #2e9d47; box-shadow: 0 0 0 3px #d1f0d6; }
  .preftag { font-size: 12px; font-weight: 600; color: #2e7d32; margin-left: 8px; }
  .dif { display: inline-block; font-size: 11px; font-weight: 600; padding: 1px 7px; border-radius: 9px; margin-left: 4px; white-space: nowrap; cursor: help; }
  .dif.d1, .dif.d2 { background: #e3f5e1; color: #276b25; }
  .dif.d3 { background: #fff3c4; color: #6b5300; }
  .dif.d4 { background: #ffd8c2; color: #8a3000; }
  .dif.d5 { background: #ffc9c9; color: #9b0000; border: 1px solid #d33; }
  .slot .dif { margin: 3px 0 0; }
  .carga { font-size: 13px; margin: -4px 0 10px; padding: 4px 8px; border-radius: 6px; display: inline-block; }
  .carga.leve { background: #e3f5e1; } .carga.moderada { background: #fff3c4; } .carga.pesada { background: #ffd8c2; }
  .badges li.fora { background: #eeeef0; color: #888; text-decoration: line-through; }
  table.semana { border-collapse: collapse; width: 100%; table-layout: fixed; font-size: 12px; }
  table.semana th, table.semana td { border: 1px solid #e3e3e6; padding: 4px; vertical-align: top; min-height: 28px; }
  table.semana th { background: #f0f0f3; font-weight: 600; text-align: center; }
  table.semana th.hora { width: 90px; font-weight: 500; color: #555; background: #fafafa; }
  .slot { border-radius: 4px; padding: 4px 6px; font-weight: 600; line-height: 1.25; }
  .slot small { font-weight: 400; opacity: 0.75; display: block; font-size: 10.5px; }
  .nenhuma { padding: 18px; background: #fff; border: 1px dashed #aaa; border-radius: 8px; }
  .nenhuma ul { margin: 8px 0 0; padding-left: 22px; }
"""


def render_html(combos_with_score, turmas, candidates, current_sem, pending_codes, out_path):
    bands = sorted({(t["hora_inicio"], t["hora_fim"]) for t in turmas}, key=lambda x: (parse_time(x[0]), parse_time(x[1])))
    sem_start = min((parse_date(t["data_inicio"]) for t in turmas if t.get("data_inicio")), default=None)
    color_map = {t["cadeira_codigo"]: color_for(t["cadeira_codigo"]) for t in turmas}
    cand_by_code = {c["cadeira_codigo"]: c for c in candidates}
    cand_codes = set(cand_by_code.keys())

    out = []
    w = out.append
    w("<!doctype html><html lang='pt-br'><head><meta charset='utf-8'>")
    w(f"<title>Grades possíveis — {current_sem}º semestre</title>")
    w(f"<style>{CSS}</style></head><body>")
    w("<header>")
    w(f"<h1>Grades possíveis — {current_sem}º semestre</h1>")
    w(f"<p>{len(combos_with_score)} combinação(ões) maximal(is) a partir de {len(candidates)} cadeira(s) candidata(s).</p>")
    w("<p class='legenda'>" + " ".join(f"<span class='mod {c}'>{i} {k}</span> {e}" for c, i, k, e in MODALIDADES.values()) + "</p>")
    w("</header>")
    w(controles_html())
    w("<main>")

    if not combos_with_score:
        w("<div class='nenhuma'><strong>Nenhuma combinação encontrada.</strong>")
        if candidates:
            w("<p>Cadeiras candidatas:</p><ul>")
            for c in candidates:
                w(f"<li>{c['cadeira_codigo']} {c['cadeira_nome']}</li>")
            w("</ul>")
        w("</div>")

    for idx, (combo, sc) in enumerate(combos_with_score, 1):
        items = [turmas[i] for i in combo]
        items_by_day = {d: [] for d in DIAS}
        for t in items:
            if t["dia"] in items_by_day:
                items_by_day[t["dia"]].append(t)
        included_codes = {t["cadeira_codigo"] for t in items}
        excluded = sorted(cand_codes - included_codes)

        st = status_dias(items)
        noites = sum(1 for v in st.values() if v == "presencial")
        w(f"<section class='grade' data-ordem='{idx}' data-noites='{noites}' data-dias='{json.dumps(st)}'>")
        w(f"<h2>Grade #{idx} — {sc[2]} créditos · {len(items)} cadeira(s)<span class='preftag'></span></h2>")
        w(f"<div class='score'>{sc[0]} do semestre atual · {sc[1]} pendente(s) anterior(es)</div>")
        w(f"<div class='modres'>{resumo_modalidades(items)}</div>")
        w(carga_resumo(items))
        w("<ul class='badges'>")
        for t in sorted(items, key=lambda x: (x["semestre"], x["cadeira_codigo"])):
            cls = "atual" if t["semestre"] == current_sem else "pendente"
            w(f"<li class='{cls}'>{t['cadeira_codigo']} {t['cadeira_nome']} · {t['turma']} · {t['dia']} {t['hora_inicio']} {mod_chip(t)}{dif_chip(t['cadeira_codigo'])}</li>")
        for code in excluded:
            c = cand_by_code[code]
            w(f"<li class='fora'>{code} {c['cadeira_nome']}</li>")
        w("</ul>")

        w("<table class='semana'><thead><tr><th class='hora'>Horário</th>")
        for d in DIAS:
            w(f"<th>{DIAS_LABEL[d]}</th>")
        w("</tr></thead><tbody>")
        for hi, hf in bands:
            has_any = any(
                (t["hora_inicio"], t["hora_fim"]) == (hi, hf)
                for t in items
            )
            if not has_any:
                continue
            w("<tr>")
            w(f"<th class='hora'>{hi}–{hf}</th>")
            for d in DIAS:
                cell_parts = []
                for t in items_by_day[d]:
                    if (t["hora_inicio"], t["hora_fim"]) == (hi, hf):
                        bg = color_map[t["cadeira_codigo"]]
                        note = half_label(t, sem_start)
                        remota = " remota" if t.get("modalidade") in ("Online (Teams)", "EAD + Teams quinzenal") else ""
                        cell_parts.append(
                            f"<div class='slot{remota}' style='background:{bg}'>{t['cadeira_codigo']}"
                            f"<small>{t['cadeira_nome']}</small>"
                            f"<small>{t['turma']}</small>{note}{mod_chip(t)}{dif_chip(t['cadeira_codigo'])}</div>"
                        )
                w(f"<td>{''.join(cell_parts)}</td>")
            w("</tr>")
        w("</tbody></table></section>")

    w("</main></body></html>")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("".join(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--current", required=True, type=int)
    ap.add_argument("--pending", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--dificuldade", default="", help="JSON {codigo: {nivel, motivo}}")
    args = ap.parse_args()
    carregar_dificuldade(args.dificuldade)

    with open(args.data, "r", encoding="utf-8") as f:
        all_data = json.load(f)

    pending = {p.strip() for p in args.pending.split(",") if p.strip()}
    candidates_turmas = [
        t for t in all_data
        if t["semestre"] == args.current or t["cadeira_codigo"] in pending
    ]
    by_code = {}
    for t in candidates_turmas:
        by_code.setdefault(t["cadeira_codigo"], t)
    candidates = list(by_code.values())

    if not candidates_turmas:
        render_html([], candidates_turmas, candidates, args.current, pending, args.out)
        print(f"sem turmas candidatas. arquivo salvo em {args.out}", file=sys.stderr)
        return

    combos = list(enumerate_max_combos(candidates_turmas))
    scored = sorted(
        ((c, score(c, candidates_turmas, args.current, pending)) for c in combos),
        key=lambda x: x[1],
        reverse=True,
    )
    render_html(scored, candidates_turmas, candidates, args.current, pending, args.out)
    print(f"{len(scored)} combinações salvas em {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
