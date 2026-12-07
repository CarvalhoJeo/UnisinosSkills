---
name: grade-unisinos
description: Use when the user asks to mount a class schedule (grade de horários) for Unisinos based on a PDF of course offerings. Generates HTML pages in the PDF folder with the valid schedule combinations — prioritizing pending past-semester courses, treating transversal electives as a pick-k pool, highlighting bottlenecks (courses that never fit together, single-slot courses) — and opens them in the browser. Uses the student's histórico escolar PDF, if present, to detect what was already taken. Triggers in pt-br/en — "monta a grade", "grades possíveis", "combinar cadeiras", "grade-unisinos", "horários da Unisinos".
---

# grade-unisinos

Generate HTML pages with the schedule combinations the student can build from
a Unisinos course-offering PDF (`grade-*.pdf`).

## When to use

- User has a `grade-*.pdf` from Unisinos (system-generated, lists offered
  turmas per semester) and wants help building a schedule.
- User says "monta as grades possíveis pra mim", "vamos planejar minha
  matrícula", "grade-unisinos".

## Workflow

`<skill_dir>` below = the "Base directory for this skill" shown when the
skill is loaded (works both as a plugin and in `~/.claude/skills/`).

Use `AskUserQuestion` for the interactive prompts. Talk to the user in pt-br.

### 1. Ask for the PDF path

Always ask which grade PDF to use, even if one is obvious. List candidates:

```bash
ls -1t ~/Documents/Unisinos/*sem/grade-*.pdf 2>/dev/null | head -5
```

Present them as options. Never auto-pick without confirmation.

### 2. Look for the histórico escolar

In the same folder, look for the transcript PDF (usually
`<Nome>_<Curso>.pdf`, title "Histórico Digital - Parcial"). If it exists,
read it with `Read`. Collect:

- **Aprovado - Cursado** → already done, never a candidate.
- **Pendente** in the current period → being taken now. Assume the student
  passes them (exclude from candidates) and **say this assumption explicitly**
  in the report, offering to re-run if they fail something.

The transcript contains personal data (CPF, RG, etc.) — use it only to
compute the course list; never repeat it back or write it anywhere.

### 3. Read and parse the offering PDF

`pdftotext`, `pypdf`, `fitz` and `pdfplumber` are usually **not** installed —
don't waste calls trying them. Read the PDF with the `Read` tool, then write
the relevant text (section headers, `<codigo> - <nome>` lines, turma lines
**and the `Info:` line right after each turma — keep them, they carry the
modality**) to a scratch file and parse it:

```bash
python3 <skill_dir>/scripts/parse_text.py \
  --raw <scratch>/raw.txt --out /tmp/grade-parsed.json [--sem-manha]
```

The parser handles: `Nº SEMESTRE` headers (`OPTATIVAS` → `semestre: null`),
skips `(Sem oferta...)` blocks and turmas with dia `--` (Estágio, Projeto
Aplicado), converts `d/m/yyyy` → ISO, single dates → same start/end, and
turns each turma's `Info:` line into `info` + `modalidade`:

| Info contains | `modalidade` | Shown as |
|---|---|---|
| "todos os encontros serão presenciais" | Presencial | 🏫 Presencial |
| "encontros serão online ... Microsoft Teams" | Online (Teams) | 💻 Online ao vivo |
| "atividades autodirigidas ... Moodle ... a cada 15 dias ... Teams" | EAD + Teams quinzenal | 📅 EAD · Teams a cada 15 dias |
| no Info line | Sem info | ❔ Sem info |

**Filter morning classes**: the student works/studies at night — use
`--sem-manha` (drops turmas starting before 12:00) unless they say otherwise.
Report which turmas were dropped.

### 4. Current semester and pending courses

- Current semester: skip the question if the user already said it.
  Note: "estou no 5º" usually means the *upcoming* period in the PDF is the
  5th semester.
- Pending = courses from semesters `< current` that have offered turmas and
  are not done/in-progress per the transcript. If there is no transcript,
  list them and ask the user to reply with the codes.

### 5. Ask how many transversais

Explain briefly, then ask (AskUserQuestion, multiSelect ok): generate with
2 / 1 / 0 transversais? Default `2,1`.

**Transversais — what we know (and don't):**

- The matrix has slots named **"Optativa - Transversal"** (e.g. 001023–001026
  in the 5º semestre, 2 créditos each). The 2-credit courses listed in that
  semester (codes `0010xx`, plus English twins like 010929) are an **à-la-carte
  menu to fill those slots — the student does NOT take all of them.**
- There is **no confirmed rule** of how many per semester; the PDFs don't say.
  Tell the student to confirm with the coordenação / Matriz Curricular in
  Minha Unisinos. Never state a number as fact.
- The script uses a heuristic: *2 credits in the current semester =
  transversal*. Known exception risk: **031505 Gêneros de Divulgação
  Científica** — different code family, resembles the mandatory 040359
  Produção Textual Acadêmica, may be mandatory. Flag it to the user; if they
  confirm it's mandatory, pass it in `--obrigatorias`.
- Without separating transversais, the plain generator explodes (≈1500
  combinations) — always use `opcoes.py` as the main output.

### 6. Assess difficulty (Claude's own evaluation — inform, never filter)

Before generating, **you (Claude) evaluate every candidate course** (principal,
pending and transversais) and write `<pdf_dir>/dificuldade.json`:

```json
{"061988": {"nivel": 5, "motivo": "Transistores, amp-ops... continua Circuitos em CC, onde você tirou 7,7."}}
```

- `nivel` 1–5: 1 Leve · 2 Tranquila · 3 Média · 4 Puxada · 5 Muito difícil.
- Base it on (a) what the course typically covers (math load, labs,
  projects, programming volume, language — English-taught transversais) and
  (b) **the student's transcript**: grades in the courses it builds on
  (e.g. Eletrônica Analógica ← Circuitos em CC; OAC ← Sistemas Digitais /
  Microprocessados). Cite those grades in `motivo`, in pt-br, 1–2 sentences.
- This is an **estimate**: say so in the report, and suggest asking veterans
  about who teaches each turma. **Never drop or reorder combinations because
  of difficulty** — it is shown as information only.

### 7. Run the generators

Output dir = PDF folder.

```bash
S=<skill_dir>/scripts
# Main page: prioritized, with transversais and bottleneck highlights
python3 $S/opcoes.py --data /tmp/grade-parsed.json --current <N> \
  --pending <csv> [--obrigatorias <csv>] --transversais 2,1 \
  --dificuldade "<pdf_dir>/dificuldade.json" \
  --out "<pdf_dir>/grades-com-transversais.html"
# Optional: raw maximal combinations (all candidates, no transversal logic)
python3 $S/generate.py --data /tmp/grade-parsed.json --current <N> \
  --pending <csv> --dificuldade "<pdf_dir>/dificuldade.json" \
  --out "<pdf_dir>/grades.html"
```

`opcoes.py` produces:

- **⚠️ Maiores empecilhos** block at the top: pairs of principal courses that
  never fit together (e.g. two courses only offered Thursday 19:30), courses
  with a single time slot, courses with options, the most contested weekday,
  and the max number of principal courses that fit.
- Sections per k transversais: **Prioridade** (includes all pending courses)
  and **Alternativa** (leaves some pending out).
- Identical turmas of the same transversal are merged ("A ou B").
- Each grade shows what is left out ("fica de fora").
- **Modality highlights**: legend in the header; a colored chip on every
  course (badge, grid cell and bottleneck list); remote courses get a dashed
  border in the grid; each grade shows "🏫 N noite(s) no campus (dias) ·
  💻/📅 N remota(s)"; the bottleneck block lists every offered transversal
  with its modality, weekday and half of the semester.
- **🎛️ Preferências panel** (client-side JS, both pages): shortcut buttons
  "Priorizar remoto na segunda / na sexta / segunda e sexta / Limpar" and a
  select per weekday (Indiferente · Sem ir ao campus · Com aula remota ·
  Livre). Grades are re-sorted by how many preferences they meet (matches get
  a green border and "✓ atende"), with options "Mostrar só as que atendem"
  and "Desempatar por menos noites no campus". Each section header shows how
  many grades match. Day status: *presencial* if any presencial/sem-info
  class that day, *remoto* if only Online/EAD classes, *livre* otherwise.
- **🧠 Difficulty** (with `--dificuldade`): chip per course (hover shows the
  reason), "Carga estimada: leve/moderada/pesada (pts)" per grade with the
  heavy courses named, and a "Dificuldade estimada" list in the bottleneck
  block.

### 8. Open and report

`open` the HTML. Report concisely in pt-br: how many options per section,
the main bottleneck (which day/pair), which transversais fit (in which half
of the semester and with which modality), how many nights on campus, how
many grades satisfy common preferences (e.g. remote Monday/Friday), the
hardest courses per your assessment, and the assumptions made (passing
current courses, transversal heuristic, morning filter, difficulty is an
estimate).

## Notes and lessons learned

- **Half-semester courses** (e.g. 22/02→01/05 vs 03/05→03/07) do not
  conflict even at the same day/time — conflicts use real date overlap.
  Labels "1ª/2ª metade" are computed relative to the semester start date
  (earlier bug: labels assumed an August start and showed everything as
  "1ª metade" in the 1st semester of the year).
- "Maximal" in `generate.py` = no further turma can be added. Bron–Kerbosch
  on the compatibility graph; don't enumerate by hand.
- **Prerequisites are not in the offering PDF.** Don't present inferred
  prerequisites as facts (e.g. "Estruturas de Dados → Estruturas Avançadas" is
  a guess from names). Ask the user to paste the matrix/prerequisite info if it
  matters.
- **Reading Minha Unisinos in the browser**: the user's browser may be
  **Dia** (Chromium). Claude in Chrome / chrome-devtools / Playwright open
  *separate* browsers without the user's login. Tab titles/URLs can be listed
  via `osascript -e 'tell application "Dia" to get {title, URL} of tabs of windows'`,
  but reading page content needs Dia launched with
  `--enable-applescript-javascript`, and Dia refuses AppleScript `quit`
  ("User canceled"). Don't loop on this — ask the user to paste the page text
  (Cmd+A, Cmd+C) or skip it.
- EAD/Online turmas still have an official weekday/time, so they are treated
  as conflicting with anything at that slot (the enrollment system likely
  blocks it too). Point out when a remote transversal only fails because of
  that — the student may want to check with the secretaria.
- Keep the student's priorities: no morning classes, pending courses first,
  highlight bottlenecks instead of dumping hundreds of combinations.
