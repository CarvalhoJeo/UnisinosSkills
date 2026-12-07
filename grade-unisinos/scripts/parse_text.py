#!/usr/bin/env python3
"""Converte o texto da oferta (copiado do PDF via Read) em JSON de turmas.

Entrada: arquivo texto com cabeçalhos "Nº SEMESTRE"/"OPTATIVAS", linhas
"<codigo> - <nome>" e linhas de turma
"<turma> <cred> <dia> <hh:mm> às <hh:mm> <d/m/aaaa> a <d/m/aaaa>".
Linhas "Info:", "Turma Créd...", "(Sem oferta...)" e turmas com dia "--" são ignoradas.
"""
import argparse
import json
import re


def iso(s):
    d, m, y = (int(x) for x in s.split("/"))
    return f"{y:04d}-{m:02d}-{d:02d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sem-manha", action="store_true",
                    help="descarta turmas que começam antes das 12:00")
    args = ap.parse_args()

    sem = cod = nome = None
    out, descartadas = [], []
    turma_re = re.compile(
        r"(\S+)\s+(\d+)\s+(\S+)\s+(\d\d:\d\d)\s+às\s+(\d\d:\d\d)\s+"
        r"(\d+/\d+/\d{4})(?:\s+a\s+(\d+/\d+/\d{4}))?"
    )
    for line in open(args.raw, encoding="utf-8"):
        line = line.strip()
        if m := re.match(r"(\d+)º SEMESTRE", line):
            sem = int(m[1])
            continue
        if line == "OPTATIVAS":
            sem = None
            continue
        if m := re.match(r"(\d{6}) - (.+)", line):
            cod, nome = m[1], m[2]
            continue
        m = turma_re.match(line)
        if not m:
            continue
        t = dict(
            semestre=sem, cadeira_codigo=cod, cadeira_nome=nome, turma=m[1],
            creditos=int(m[2]), dia=m[3], hora_inicio=m[4], hora_fim=m[5],
            data_inicio=iso(m[6]), data_fim=iso(m[7] or m[6]),
        )
        if args.sem_manha and int(t["hora_inicio"][:2]) < 12:
            descartadas.append(t)
            continue
        out.append(t)

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"{len(out)} turmas salvas em {args.out}")
    for t in descartadas:
        print(f"descartada (manhã): {t['turma']} {t['cadeira_nome']} {t['dia']} {t['hora_inicio']}")


if __name__ == "__main__":
    main()
