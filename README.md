# Unisinos Skills 🎓

Skills do [Claude Code](https://claude.com/claude-code) para estudantes da
**Unisinos**. Você fala com o Claude em português e ele faz o trabalho chato:

| Skill | O que faz | Como chamar |
|---|---|---|
| **`grade-unisinos`** | Monta todas as grades de horário possíveis a partir do PDF de oferta de turmas, destaca os conflitos e abre uma página interativa no navegador. | `/grade-unisinos` ou "monta minha grade" |
| **`planos-de-ensino-setup-calendar`** | Lê os PDFs dos Planos de Ensino e cria no Google Calendar os eventos de provas (Grau A/B/C), entregas e atividades integradoras. | `/planos-de-ensino-setup-calendar` ou "marca as provas dos meus planos no calendar" |

---

## Instalação

### Opção 1: como plugin (recomendado)

Dentro do Claude Code, rode:

```
/plugin marketplace add CarvalhoJeo/UnisinosSkills
/plugin install unisinos-skills@unisinos-skills
```

Reinicie o Claude Code (`/exit` e abra de novo). Pronto, as skills aparecem em `/`.

Para atualizar depois:

```
/plugin marketplace update unisinos-skills
```

### Opção 2: copiando as pastas

```bash
git clone https://github.com/CarvalhoJeo/UnisinosSkills.git
mkdir -p ~/.claude/skills
cp -r UnisinosSkills/skills/* ~/.claude/skills/
```

> Use **uma** das duas opções. Se instalar das duas formas, as skills aparecem duplicadas.

### Requisitos

- **Claude Code** instalado e logado.
- **Python 3** (vem no macOS; no Windows instale pelo [python.org](https://www.python.org/downloads/)).
  Os scripts usam só a biblioteca padrão, sem `pip install`.
- Só para a skill de calendário: uma **integração com o Google Calendar**.
  O jeito mais fácil é ativar o conector em
  [claude.ai/settings/connectors](https://claude.ai/settings/connectors) e reiniciar o Claude Code.

---

## `grade-unisinos`: montar a grade da matrícula

### 1. Baixe os PDFs

1. **Oferta de turmas**: no Minha Unisinos, abra *Consulta de turmas* e salve o PDF da sua
   matriz curricular (o arquivo costuma se chamar `grade-GR.....pdf`).
2. **Histórico escolar** (opcional, mas recomendado): baixe o *Histórico Digital - Parcial*.
   Com ele o Claude descobre sozinho o que você já fez e o que está cursando.

Coloque os dois numa pasta, por exemplo:

```
~/Documents/Unisinos/5sem/
├── grade-GR16047-001-003.pdf
└── Seu Nome_Seu Curso.pdf      ← histórico
```

> Se você usar a pasta `~/Documents/Unisinos/<N>sem/`, o Claude acha o PDF sozinho.
> Em outra pasta, é só informar o caminho quando ele perguntar.

### 2. Rode

Abra o Claude Code **nessa pasta** e diga algo como:

```
/grade-unisinos estou no 5º semestre, o histórico está na pasta
```

O Claude vai:

1. Confirmar qual PDF usar.
2. Ler o histórico (o que já foi aprovado e o que está em andamento).
3. Montar as cadeiras candidatas: as do semestre atual e as pendentes de semestres anteriores.
4. Perguntar quantas **transversais** você quer fazer (1, 2…).
5. **Avaliar a dificuldade** de cada cadeira com base no conteúdo e nas suas notas.
6. Gerar o HTML e abrir no navegador.

### 3. O que aparece na página (`grades-com-transversais.html`)

- **⚠️ Maiores empecilhos**: cadeiras que nunca cabem juntas (ex.: duas que só têm turma na
  quinta 19:30), cadeiras com horário único, o dia mais disputado e quantas cadeiras cabem no máximo.
- **🎛️ Preferências**: botões como *"Priorizar remoto na segunda"* e *"…na sexta"*, mais uma escolha
  por dia (*sem ir ao campus*, *com aula remota*, *livre*). As grades que atendem sobem e ficam
  com borda verde.
- **Modalidade de cada cadeira**: 🏫 Presencial · 💻 Online ao vivo (Teams) ·
  📅 EAD com Teams a cada 15 dias. Cada grade mostra quantas noites você vai ao campus.
- **🧠 Dificuldade estimada**: avaliação do Claude, de *Leve* a *Muito difícil*, com o motivo
  (passe o mouse). Cada grade mostra a carga total (*leve/moderada/pesada*).
  **É só informativa: nenhuma grade é escondida por isso.**
- Seções **Prioridade** (inclui todas as pendentes) e **Alternativa**, para cada quantidade de
  transversais, sempre mostrando o que *fica de fora*.
- Cadeiras de meio semestre (1ª metade / 2ª metade) são tratadas certo: duas no mesmo horário,
  uma em cada metade, **não** conflitam.

Também é gerado `grades.html`, com todas as combinações máximas, sem a lógica de transversais.

### Limitações conhecidas

- **Pré-requisitos não estão no PDF de oferta.** O Claude não inventa pré-requisitos;
  se importar, cole a matriz curricular na conversa.
- **Quantas transversais são obrigatórias por semestre** não aparece nos PDFs. Confirme com a
  coordenação. Cadeiras de 2 créditos do semestre são tratadas como opções de transversal; se
  alguma for obrigatória (ex.: *Gêneros de Divulgação Científica* em algumas matrizes), avise o Claude.
- Turmas EAD/online ainda têm dia e horário oficiais, então contam como conflito naquele horário.
- O padrão é **descartar turmas de manhã**. Se você estuda de dia, é só dizer.

---

## `planos-de-ensino-setup-calendar`: provas no Google Calendar

1. Baixe os **Planos de Ensino** (PDF) de cada cadeira para uma pasta, por exemplo
   `~/Documents/Unisinos/5sem/`.
2. No Claude Code, diga:

   ```
   /planos-de-ensino-setup-calendar
   ```

3. O Claude lê os planos, mostra a lista de datas encontradas (Grau A/B/C, atividade integradora,
   entregas) para você conferir e só então cria os eventos no seu Google Calendar.

Se o Google Calendar não estiver conectado, a skill para e explica como conectar.

---

## Privacidade

Tudo roda na sua máquina, pelo seu Claude Code. O histórico escolar tem dados pessoais
(CPF, RG, matrícula): a skill usa ele **só** para saber quais cadeiras você já fez e não grava
esses dados em lugar nenhum. Os arquivos gerados (`grades*.html`, `dificuldade.json`) ficam na
pasta dos seus PDFs.

## Estrutura do repositório

```
.claude-plugin/
├── marketplace.json      # permite o /plugin marketplace add
└── plugin.json           # manifesto do plugin
skills/
├── grade-unisinos/
│   ├── SKILL.md
│   └── scripts/
│       ├── parse_text.py # texto da oferta → JSON (modalidade, filtro de manhã)
│       ├── generate.py   # combinações máximas + renderização HTML
│       └── opcoes.py     # página principal: transversais, empecilhos, preferências
└── planos-de-ensino-setup-calendar/
    └── SKILL.md
```

## Contribuindo

Achou um bug ou o PDF da sua matriz veio num formato diferente? Abra uma
[issue](https://github.com/CarvalhoJeo/UnisinosSkills/issues) ou mande um PR.
Para validar o plugin antes de enviar:

```bash
claude plugin validate .
```

Projeto de estudante, sem vínculo oficial com a Unisinos.
