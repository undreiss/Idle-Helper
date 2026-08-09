# Idle Helper Desktop

Um ajudante que joga **Baiak Idle** e **Poke Idle World** por você. Ele abre uma
janela do Chrome, entra no site, faz o login e cuida das rotinas repetitivas —
caçar, voltar pra cidade quando a party apanha, guardar o loot, vender, pegar as
recompensas diárias.

É de graça, é local e é aberto. **Não tem cadastro, não tem licença, não tem
nada bloqueado.**

| Jogo | Site |
|---|---|
| Baiak Idle | `baiakidle.com` |
| Poke Idle World | `poke.idleworld.online` |

Os dois são independentes: cada um tem seu login, suas preferências e seu perfil
de Chrome separado.

---

## Índice

- [Instalar](#instalar) — [com o executável](#opção-a--executável-mais-fácil) ·
  [com Python](#opção-b--com-python-instalado)
- [Usar](#usar-pela-primeira-vez)
- [O que cada função faz](#o-que-cada-função-faz) —
  [Baiak](#baiak-idle) · [Poke](#poke-idle-world)
- [Atualizações](#atualizações)
- [Onde ficam seus dados](#onde-ficam-seus-dados)
- [Perguntas comuns](#perguntas-comuns)
---

## Instalar

Você precisa do **Google Chrome instalado** — o app usa o Chrome que já está na
sua máquina. Ele **não** baixa navegador nenhum.

### Opção A — executável (mais fácil)

Não precisa de Python nem de nada.

1. Vá na **página de releases** do projeto.
2. Baixe o `IdleHelper.exe`.
3. Dê dois cliques.

Na primeira execução o Windows pode mostrar um aviso azul de *"O Windows
protegeu o computador"*. Isso acontece com todo executável sem assinatura digital
paga — clique em **Mais informações → Executar assim mesmo**. Se preferir não
confiar, use a Opção B: o código é o mesmo e está todo aqui.

Também na primeira execução, o app baixa sozinho o *chromedriver* compatível com
o seu Chrome (é a peça que permite controlar o navegador). Isso leva alguns
segundos e acontece uma vez só.

### Opção B — com Python instalado

Precisa de **Python 3.10 ou mais novo**.

**Windows**, com dois cliques:

1. Baixe o código (botão verde **Code → Download ZIP**) e extraia.
2. Dê dois cliques em **`INSTALAR.bat`** — ele cria um ambiente isolado e instala
   as dependências.
3. Daí em diante, abra o app com **`IdleHelper.bat`**.

**Windows, Linux ou macOS**, pelo terminal:

```bash
python -m venv .venv
```

```bash
.venv\Scripts\activate
```

> No Linux/macOS o comando de ativação é `source .venv/bin/activate`.

```bash
pip install -r requirements.txt
```

```bash
python run.py
```

---

## Usar pela primeira vez

1. **Escolha o jogo** no seletor do topo da janela.
2. **Preencha o login do jogo** e clique em **Conectar**.
   - É o login **do jogo**, não de conta nenhuma deste app — este app não tem
     conta.
   - Marcando *"Salvar o login nesta máquina"*, ele fica guardado só no seu
     computador para a próxima vez.
   - Prefere não digitar a senha aqui? Deixe os campos **em branco** e clique em
     Conectar: o Chrome abre e você entra na mão. Como o perfil do navegador é
     guardado, normalmente isso só é preciso uma vez.
3. **Marque as rotinas** que você quer, no painel da esquerda.
4. Clique em **Ligar Helper**.

O botão vira **Parar Helper** enquanto estiver rodando. Você pode marcar e
desmarcar rotinas com o helper ligado — vale já na próxima passada.

### Parar não fecha o navegador

São dois botões diferentes de propósito:

- **Parar** — encerra o bot e **deixa o Chrome aberto**, pra você poder olhar a
  tela do jogo e entender o que aconteceu.
- **Fechar navegador** — esse sim fecha a janela do Chrome.

### Captcha e verificação em duas etapas

O app **não resolve captcha** e **não responde código de verificação**. Quando o
site pede, ele preenche o que dá, avisa no log e espera você. A janela do Chrome
fica aberta; assim que o jogo carregar, ele retoma sozinho.

---

## O que cada função faz

Tudo é opcional. Marque só o que você quer.

### Baiak Idle

| Função | O que faz |
|---|---|
| **Auto Hunt** | Quando você cai na cidade (party morta, volta manual, o que for), leva o grupo de volta pra hunt escolhida em *Hunt alvo*. |
| **Auto Collect Daily Reward** | Coleta o resumo da hunt offline ao conectar e resgata a recompensa diária assim que o aviso aparece na tela — inclusive quando vira o dia com o app já ligado. |
| **Auto Boss** | Enfrenta os bosses na ordem da lista que você montar, pulando os travados e os em cooldown. Ligar o Auto Boss **suspende** o Auto Return e o Auto Hunt: durante a luta a party fica machucada, e voltar pra cidade cancelaria o boss no meio. Ao terminar, o que estava ligado antes volta sozinho. |
| **Auto Return** | Volta pra cidade quando a party não aguenta mais: menos sobreviventes que o mínimo, ou o último sobrevivente com a vida abaixo do limite que você definir. |
| **Auto Transfer** | Sobe da Loot Pouch pra Backpack tudo que for das raridades marcadas. |
| **Auto Loot** | Controle por **item**, mais fino que o filtro de raridade. Veja abaixo. |
| **Auto Sell** | Vende o conteúdo da Loot Pouch quando o botão de venda está disponível. |
| **Auto Collect - Boss** | Recolhe as bags de recompensa que os bosses deixam no Armazém. Veja abaixo — **leia o aviso**. |

#### Auto Loot — limite por item

Digite parte do nome do item (a busca cobre mais de 700 itens do jogo), escolha
na lista, e ele fica salvo com dois controles:

| Controle | O que faz |
|---|---|
| **raridade mínima** | O item só é guardado a partir dessa raridade. |
| **quantidade máxima** | Conta quantos você **já tem na backpack** e para aí. Deixando **em branco, é sem limite**. |

Exemplo: *Soul orb, mínimo Common, máximo 200* guarda soul orbs até você ter
200 na backpack e ignora o resto.

Item que está nesta lista **não** passa mais pelo filtro de raridade do Auto
Transfer — se você o listou e ele não atendeu às suas condições, é porque você
não o quer. Itens fora da lista continuam seguindo as raridades marcadas.

> **Materiais** (pérolas, gemas pequenas, essências, tokens) não têm raridade no
> jogo — ele os trata como *Common*. Ao limitar a quantidade deles, deixe a
> raridade mínima em **Common**.

O campo aceita qualquer texto, não só o que está na lista embutida: o jogo ganha
itens a cada atualização. O nome precisa bater com o do jogo (maiúsculas e
espaços não importam).

#### Auto Collect - Boss

Quando você derrota um boss, a recompensa não cai na mão: ela vira uma **bag**
que fica esperando no **Armazém → Reward Chest**. Com esta opção ligada, o app
vai buscar essas bags sozinho.

> ### ⚠️ Leia antes de ligar
>
> Para esvaziar as bags, o app precisa **desligar a proteção do loot de boss** —
> é ela que impede o jogo de vender esse loot. Com a proteção desligada, **tudo
> que for coletado será vendido** pelo Auto Sell.
>
> **O que se salva:** os itens que estiverem na lista do **Auto Loot**, com o
> Auto Loot **ligado**. Eles sobem para a backpack antes da venda.
>
> **O que se perde:** todo o resto. Se você quer guardar alguma coisa de boss,
> **coloque na lista do Auto Loot antes de ligar isto.**
>
> A proteção é do jogo e volta sozinha depois da primeira venda; o app a desliga
> de novo a cada rodada, enquanto ainda houver bag para abrir.

**Quando roda:** ao terminar os bosses da lista, antes de voltar para a hunt.

**Como funciona quando a Loot Pouch enche** — que é o caso normal, porque as
bags trazem muito item de uma vez:

1. Abre o Armazém, vai na aba *Reward Chest* e clica em *Coletar tudo*.
2. Se sobraram bags, é porque a pouch encheu. O app **devolve o controle**: a
   caçada continua normalmente.
3. Na próxima venda do Auto Sell a pouch esvazia, e ele retoma a coleta sozinho.
4. Repete até não sobrar bag nenhuma.

**Quem desliga a proteção é o Auto Sell, não a coleta.** O jogo restaura a
proteção depois de cada venda, então o momento certo de liberá-la é o da venda —
e só quando ela está de fato segurando alguma coisa. O sinal disso é o aviso que
aparece na Loot Pouch (*"N item(ns) de boss protegido(s)"*): sem ele, o app não
encosta na configuração da venda.

Ou seja: o personagem **não fica parado** esperando. Enquanto as bags aguardam,
o Auto Hunt segue caçando.

**Precisa do Auto Sell ligado.** É a venda que abre espaço na pouch. Com o Auto
Sell desligado e bags sobrando, o app avisa no log e para — ele não vende por
conta própria fora dessa rotina.

### Poke Idle World

| Função | O que faz |
|---|---|
| **Auto Hunt** | Viaja até a hunt escolhida e mantém o time curado. |
| **Auto Catch** | Captura pokémon usando as pokébolas na ordem de prioridade que você definir. No modo personalizado, você monta uma lista de pokémon específicos e quantos quer de cada um. |
| **Auto compra de pokébolas** | Repõe as bolas na loja quando o estoque acaba. |

---

## Atualizações

**O app nunca se atualiza sozinho, e isso é de propósito.** Um programa que baixa
e executa código da internet sem ninguém olhar é um programa em que você precisa
confiar cegamente. Aqui não é assim.

O que acontece de verdade:

1. Ao abrir, o app faz **uma consulta anônima** ao GitHub perguntando qual é a
   última versão publicada. Ele **não manda nada** da sua máquina — nem versão,
   nem login, nem identificador, nem configuração. É só uma pergunta.
2. Se houver versão mais nova, aparece uma **faixa amarela** no topo da janela,
   com a versão nova e a que você está usando.
3. Clicando em **Baixar no GitHub**, ele abre a página de releases **no seu
   navegador**. Quem baixa e instala é você, vendo o que está pegando.
4. Não quer agora? **Dispensar** some com a faixa.

Sem internet, atrás de um proxy ou com o GitHub fora do ar, a consulta falha em
silêncio e o app funciona normalmente — é aviso, não requisito.

**Como atualizar, na prática:**

- *Usa o executável:* baixe o `IdleHelper.exe` novo e substitua o antigo. Suas
  preferências e o login salvo **não** se perdem: ficam fora do programa (veja a
  seção seguinte).
- *Usa o código:* baixe o ZIP novo, ou `git pull` se você clonou. Se o
  `requirements.txt` tiver mudado, rode o `INSTALAR.bat` de novo.

---

## Onde ficam seus dados

Tudo que é seu fica **na sua máquina**, fora da pasta do programa — por isso
atualizar não apaga nada.

| Windows | `%LOCALAPPDATA%\IdleHelperDesktop\` |
|---|---|
| Linux / macOS | `~/.config/IdleHelperDesktop/` |

Lá dentro:

| Arquivo | O que é |
|---|---|
| `games/<jogo>/settings.json` | Suas preferências daquele jogo. |
| `games/<jogo>/account.json` | O login do jogo — **só existe se você marcou "salvar"**. |
| `games/<jogo>/chrome-profile/` | O perfil do Chrome. É o que mantém você logado entre as sessões. |
| `app.json` | Qual jogo estava aberto da última vez. |

Para apagar tudo, apague essa pasta. Para "esquecer" só o login, apague o
`account.json` do jogo.

O app **não envia esses dados pra lugar nenhum.** As únicas conexões que ele faz
são: o site do jogo (para jogar) e a consulta de versão ao GitHub (que não
carrega dado nenhum seu).

---

## Perguntas comuns

**Preciso deixar a janela do Chrome aberta?**
Sim. O app controla um Chrome de verdade; minimizar tudo bem, fechar não.

**Posso usar o computador enquanto roda?**
Pode. Só não feche nem interaja com a janela do Chrome que o app está usando.

**Meu antivírus reclamou do `.exe`.**
Acontece com executável Python empacotado e sem assinatura digital paga. Se
preferir não confiar no binário, use a instalação por Python: é o mesmo código,
e ele está todo neste repositório para você ler.

**O app pede minha senha do jogo. Isso é seguro?**
A senha é digitada no formulário do site, dentro do Chrome, igual você faria à
mão. Ela só é gravada no seu computador se você marcar *"salvar"*, e nunca sai
dele. Se preferir, deixe os campos em branco e faça o login você mesmo — o app
funciona igual.

**Tem risco de banimento?**
Automatizar um jogo pode violar os termos de uso dele. Isso é decisão sua, e o
risco é seu.

---


### Gerar o executável

Com Python instalado, dê dois cliques em **`BUILD_EXE.bat`** (ou rode
`pyinstaller idlehelper.spec`). O resultado sai em `dist/IdleHelper.exe`, com
cerca de 26 MB.

O `.exe` **não** embute o Chrome nem o chromedriver: o Chrome é o que a pessoa já
tem, e o chromedriver é baixado na primeira execução.

