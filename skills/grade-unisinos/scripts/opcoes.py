#!/usr/bin/env python3
"""Gera HTML de grades com N transversais, priorizando pendentes e destacando gargalos.

Separa as cadeiras candidatas em:
  - principais: semestre atual (exceto transversais) + pendentes de semestres anteriores
  - transversais: cardápio de optativas transversais do semestre atual (escolhe-se k delas)

Seções geradas, para cada k em --transversais:
  - "Prioridade": combinações que incluem TODAS as pendentes
  - "Alternativa": combinações que deixam alguma pendente de fora
No topo, um bloco "Maiores empecilhos" lista pares de cadeiras que nunca cabem
juntas e cadeiras com uma única opção de horário.
"""
import argparse
import itertools
import json
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import generate as g  # noqa: E402


def eh_transversal(t, current, obrigatorias):
    # Heurística: 2 créditos no semestre atual = opção de Optativa Transversal.
    # Códigos em --obrigatorias são forçados como cadeira principal.
    return (t["semestre"] == current and t["creditos"] <= 2
            and t["cadeira_codigo"] not in obrigatorias)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--current", required=True, type=int)
    ap.add_argument("--pending", default="")
    ap.add_argument("--obrigatorias", default="",
                    help="códigos de 2 créditos que são obrigatórios (não transversais)")
    ap.add_argument("--transversais", default="2,1",
                    help="quantidades de transversais a gerar, ex.: 2,1,0")
    ap.add_argument("--out", required=True)
    ap.add_argument("--dificuldade", default="", help="JSON {codigo: {nivel 1-5, motivo}} escrito pelo Claude")
    args = ap.parse_args()
    g.carregar_dificuldade(args.dificuldade)

    split = lambda s: {x.strip() for x in s.split(",") if x.strip()}
    pend, obrig = split(args.pending), split(args.obrigatorias)
    ks = [int(k) for k in args.transversais.split(",") if k.strip()]
    data = json.load(open(args.data, encoding="utf-8"))

    core = [t for t in data
            if (t["semestre"] == args.current and not eh_transversal(t, args.current, obrig))
            or t["cadeira_codigo"] in pend]
    # Turmas da mesma transversal com horário idêntico viram uma só ("A ou B")
    tv = {}
    for t in data:
        if eh_transversal(t, args.current, obrig):
            k = (t["cadeira_codigo"], t["dia"], t["hora_inicio"], t["hora_fim"], t["data_inicio"], t.get("modalidade"))
            if k in tv:
                tv[k]["turma"] += " ou " + t["turma"]
            else:
                tv[k] = dict(t)
    trans = list(tv.values())

    core_combos = [sorted(c) for c in g.enumerate_max_combos(core)]
    codes = lambda items: {t["cadeira_codigo"] for t in items}

    # ---- gargalos ----
    by = defaultdict(list)
    for t in core:
        by[t["cadeira_codigo"]].append(t)
    nome = {c: ts[0]["cadeira_nome"] for c, ts in by.items()}
    slots = {c: sorted({(t["dia"], t["hora_inicio"]) for t in ts}) for c, ts in by.items()}
    mods = {c: " ".join(sorted({g.mod_chip(t) for t in ts})) for c, ts in by.items()}
    juntas = defaultdict(int)
    for cc in core_combos:
        for a, b in itertools.combinations(sorted({core[i]["cadeira_codigo"] for i in cc}), 2):
            juntas[(a, b)] += 1
    nunca = [(a, b) for a, b in itertools.combinations(sorted(by), 2) if juntas[(a, b)] == 0]
    unica = sorted([c for c in by if len(slots[c]) == 1], key=lambda c: slots[c][0])
    dia_count = defaultdict(set)
    for c, ss in slots.items():
        for d, _ in ss:
            dia_count[d].add(c)
    pior_dia = max(dia_count, key=lambda d: len(dia_count[d])) if dia_count else None
    max_core = max((len(c) for c in core_combos), default=0)

    def tag(c):
        return f"<b>{nome[c]}</b> {mods[c]}{g.dif_chip(c)}" + (" <em class='pend'>pendente</em>" if c in pend else "")

    gh = ["<section class='gargalos'><h2>⚠️ Maiores empecilhos</h2>"]
    gh.append("<h3>Conflitos diretos: essas cadeiras nunca cabem juntas</h3><ul>")
    for a, b in nunca:
        why = ""
        if len(slots[a]) == 1 and slots[a] == slots[b]:
            why = f" (as duas só têm turma {slots[a][0][0]} {slots[a][0][1]})"
        gh.append(f"<li class='hard'>{tag(a)} ✕ {tag(b)}{why}</li>")
    if not nunca:
        gh.append("<li>Nenhum.</li>")
    gh.append("</ul><h3>Cadeiras com uma única opção de horário (horário travado)</h3><ul>")
    for c in unica:
        gh.append(f"<li>{tag(c)}: só {slots[c][0][0]} {slots[c][0][1]}</li>")
    gh.append("</ul><h3>Cadeiras com mais de uma opção</h3><ul>")
    for c in sorted(by):
        if c not in unica:
            gh.append(f"<li>{tag(c)}: " + " ou ".join(f"{d} {h}" for d, h in slots[c]) + "</li>")
    gh.append("</ul>")
    if pior_dia:
        gh.append(f"<p class='nota'>Dia mais disputado: <b>{pior_dia}</b> "
                  f"({len(dia_count[pior_dia])} cadeiras com turma nele). "
                  f"No máximo <b>{max_core} de {len(by)}</b> cadeiras principais cabem juntas.</p>")
    if g.DIFICULDADE:
        gh.append("<h3>🧠 Dificuldade estimada (avaliação do Claude, só informativa)</h3><ul>")
        aval = [c for c in list(by) + sorted({t["cadeira_codigo"] for t in trans}) if c in g.DIFICULDADE]
        nomes_all = {**nome, **{t["cadeira_codigo"]: t["cadeira_nome"] for t in trans}}
        for c in sorted(dict.fromkeys(aval), key=lambda c: -int(g.DIFICULDADE[c]["nivel"])):
            gh.append(f"<li>{g.dif_chip(c)} <b>{nomes_all[c]}</b>: {g.DIFICULDADE[c].get('motivo', '')}</li>")
        gh.append("</ul><p class='nota'>Estimativa baseada no conteúdo típico da cadeira e no seu histórico. "
                  "Não substitui a opinião de veteranos: o professor muda muito a dificuldade. Nada foi filtrado por causa disso.</p>")
    gh.append("<h3>Transversais ofertadas, por modalidade</h3><ul>")
    for t in sorted(trans, key=lambda t: (t.get("modalidade") != "Presencial", g.DIAS.index(t["dia"]) if t["dia"] in g.DIAS else 9, t["data_inicio"])):
        gh.append(f"<li>{g.mod_chip(t)} <b>{t['cadeira_nome']}</b> · {t['dia']} {t['hora_inicio']}–{t['hora_fim']} "
                  f"{re.sub('<[^>]+>', '', g.half_label(t, min(g.parse_date(x['data_inicio']) for x in data)))} {g.dif_chip(t['cadeira_codigo'])}</li>")
    gh.append("</ul></section>")

    def fits(items, t):
        return all(g.compatible(t, x) for x in items)

    def build(filter_fn, k):
        res = set()
        for cc in core_combos:
            items = [core[i] for i in cc]
            if not filter_fn(items):
                continue
            ok = [t for t in trans if fits(items, t)]
            for combo in itertools.combinations(ok, k):
                if all(g.compatible(a, b) for a, b in itertools.combinations(combo, 2)):
                    res.add(tuple(json.dumps(x, sort_keys=True) for x in items + list(combo)))
        return [[json.loads(s) for s in r] for r in res]

    plural = lambda k: f"{k} transversal" if k == 1 else f"{k} transversais"
    nomes_pend = " + ".join(nome[c] for c in sorted(pend) if c in nome)
    secoes = []
    for k in ks:
        if pend:
            secoes.append((f"Prioridade: todas as pendentes ({nomes_pend}) · {plural(k)}",
                           lambda it: pend <= codes(it), k))
            secoes.append((f"Alternativa: deixando alguma pendente de fora · {plural(k)}",
                           lambda it: not pend <= codes(it), k))
        else:
            secoes.append((plural(k), lambda it: True, k))

    body, nav = [], []
    cands = list({t["cadeira_codigo"]: t for t in core}.values())
    for i, (titulo, f, k) in enumerate(secoes):
        combos = build(f, k)
        if not combos:
            continue
        allt = [t for c in combos for t in c]
        idx = {json.dumps(t, sort_keys=True): n for n, t in enumerate(allt)}
        ids = lambda c: [idx[json.dumps(t, sort_keys=True)] for t in c]
        scored = sorted(((frozenset(ids(c)), g.score(ids(c), allt, args.current, pend)) for c in combos),
                        key=lambda x: (x[1][1], x[1][2], x[1][0]), reverse=True)
        tmp = tempfile.mktemp(suffix=".html")
        g.render_html(scored, allt, cands, args.current, pend, tmp)
        main_html = re.search(r"<main>(.*)</main>", open(tmp, encoding="utf-8").read(), re.S).group(1)
        body.append(f"<div id='s{i}'><h2 class='secao'>{titulo} <span>({len(scored)} opções<b class='vis'></b>)</span></h2>{main_html}</div>")
        nav.append(f"<a href='#s{i}'>{titulo}</a> ({len(scored)})<br>")
        print(f"{titulo}: {len(scored)}")

    css = g.CSS + (
        ".secao{margin:40px 0 14px;font-size:20px;border-bottom:2px solid #333;padding-bottom:6px}"
        ".secao span{color:#777;font-weight:400;font-size:15px}"
        ".badges li.fora::before{content:'fica de fora: '}"
        ".gargalos{background:#fff4f2;border:2px solid #e0533d;border-radius:10px;padding:16px 22px;margin:20px 0 30px}"
        ".gargalos h2{margin:0 0 8px;color:#b3261e}.gargalos h3{font-size:15px;margin:14px 0 6px}"
        ".gargalos li.hard{color:#b3261e;font-size:15px}"
        ".pend{background:#fbe6a2;color:#5b410a;font-style:normal;font-size:11px;padding:1px 6px;border-radius:8px}"
        ".nota{background:#fff;border-left:4px solid #e0533d;padding:8px 12px}"
    )
    html = (
        f"<!doctype html><html lang='pt-br'><head><meta charset='utf-8'>"
        f"<title>Grades {args.current}º semestre com transversais</title><style>{css}</style></head><body>"
        f"<header><h1>Grades — {args.current}º semestre, com transversais</h1>"
        "<p>Verde = semestre atual (inclui transversais) · Amarelo = pendente de semestre anterior. "
        "Turmas idênticas da mesma transversal aparecem juntas (\"ou\").</p>"
        "<p class='legenda'>" + " ".join(f"<span class='mod {c}'>{i} {k}</span> {e} &nbsp;" for c, i, k, e in g.MODALIDADES.values())
        + "<br>Cadeiras remotas aparecem com borda tracejada na grade.</p></header>"
        + g.controles_html() + "".join(gh) + "<nav>" + "".join(nav) + "</nav>" + "".join(body) + "</body></html>"
    )
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(html)
    print(f"salvo em {args.out}")


if __name__ == "__main__":
    main()
