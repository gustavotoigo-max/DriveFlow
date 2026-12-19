# DriveFlow

## Publicação: sempre as duas marcas (decisão do Gustavo, 18/12/2026)
- O DriveFlow tem duas versões com o mesmo código: **Nexotool** (site Nexotool, licença pelo site) e **Datarestore** (uso interno, fora do site). As duas têm atualização automática.
- Toda vez que uma versão nova for compilada para publicar, em qualquer conversa, publique **as duas**, sem perguntar ao Gustavo: suba a versão (`__version__` em `driveflow/version.py` e o CHANGELOG), mescle, e rode **Actions > Publicar no site Nexotool** com "publicar" marcado (`gh api -X POST repos/gustavotoigo-max/DriveFlow/actions/workflows/publicar-nexotool.yml/dispatches -f ref=main -F 'inputs[publicar]=true'`, ou peça ao Gustavo para clicar se a API recusar). O job `datarestore` (`publicar-datarestore.yml`) publica a Datarestore em seguida: release `vX.Y.Z` neste repositório com o pacote em pasta, o portátil (de onde ela se atualiza, `driveflow/updater.py`) e o instalador Datarestore.
- Nunca publicar só uma marca. Se uma falhar, corrija e publique a que faltou. No fim, passe ao Gustavo os links de download das duas.

## Padrão dos softwares Nexotool e Datarestore (vale para qualquer agente de IA)

Decisões do Gustavo (16 a 19/12/2026), conferidas no código. Siga sem perguntar; mude só com pedido explícito dele.
O mesmo bloco está no CLAUDE.md de todos os repositórios; detalhes em `padrao/PADRAO-DE-JANELA.md` dos repositórios
`identidade-visual-nexo` e `datarestore-identidade-visual`.

**Duas marcas, um código.** Todo software tem duas versões que fazem exatamente a mesma coisa: **Nexotool** (vendida
no site nexotool.com.br, repositório `win-portal`) e **Datarestore** (uso interno, fora do site; escreve-se
"Datarestore", uma palavra). A marca é escolhida só na compilação (`MARCA` / `-p:Marca=nexotool|datarestore`), nunca
por arquivo ou opção que o usuário possa trocar. Toda mudança precisa funcionar e ser conferida nas duas marcas.

**Publicação.** Ao compilar ou publicar uma versão, gere e publique **as duas marcas**, sem perguntar e nunca só uma.
As duas se atualizam sozinhas: a Nexotool pelo manifesto assinado do site (`/api/atualizacoes/<Executavel>`, release
`<produto>-vX.Y.Z` no `win-portal`); a Datarestore pelos releases `vX.Y.Z` do repositório do próprio app ou do seu
`*-download`. Não suba versão sem que o Gustavo tenha pedido a mudança. No fim, passe a ele os links das duas.

**Licença (só na Nexotool; a Datarestore abre livre).**
- Ativação com o e-mail da conta do site e a chave `WIN-XXXX-XXXX-XXXX-XXXX` (Minha conta), por `POST /api/ativar` e
  `POST /api/revalidar` (contrato em `win-portal/docs/CONTRATO-ATIVACAO.md`). O servidor NPAPcore está desligado:
  nada de login pelo navegador nem de servidor próprio.
- A resposta vem assinada (Ed25519, chave pública do site) e é conferida no programa; fica cifrada (DPAPI) em
  `%LOCALAPPDATA%\Nexotool\Licencas\<produto>.dat`.
- O computador é identificado por três peças (SHA-256 de MachineGuid, UUID da placa-mãe e série do disco do sistema),
  com o id antigo (só MachineGuid) enviado como legado para o site migrar. Python e C# geram o mesmo id.
- Sem internet, vale até `valid_until_utc`, assinado pelo site: até 30 dias desde a última conferência, renovando
  sozinho, e nunca depois do fim da compra. O programa guarda o maior horário já visto e pede internet se o relógio voltar.
- Use sempre a biblioteca do padrão; nunca escreva licença própria nem afrouxe a conferência. Python:
  `janela.exigir_licenca("<produto>")` e, antes de cada ação importante, `if not janela.confirmar_licenca(): return`.
  C#: `janela.ExigirLicenca("<produto>")` e `if (!janela.ConfirmarLicenca()) return;` (em janela WinForms própria,
  `MarcaUi.PainelLicenca` e `licenca.Confirmar()`). A ativação é sempre um cartão dentro da janela principal;
  **nunca uma janela de ativação separada**.
- O id do produto é o mesmo no app, em `win-portal/lib/products.js` e no banco do site. Links de páginas abertas no
  navegador usam `https://www.nexotool.com.br` (o login não funciona em `win-portal.vercel.app`); a API continua em
  `win-portal.vercel.app`.

**Proteção da versão Nexotool.** Apps Python são compilados com **Nuitka** (a Datarestore segue com PyInstaller);
apps C# passam pelo **Obfuscar** (`padrao/csharp/ofuscar.ps1`, só nas DLLs já listadas no build, com a API pública
mantida). Não tire essas etapas. Classes lidas por reflexão, JSON ou XAML não podem ser ofuscadas.

**Janela padrão (igual à do HexCompare).** Toda tela usa a biblioteca do padrão: `marca_ui` (PyQt5/PySide6),
`MarcaUi.WinForms` ou `MarcaUi.Wpf`. É uma **cópia** da pasta `padrao/` dos repositórios de identidade, não submódulo.
Janela sem a barra do Windows, abre em 1200 × 800 (mínimo 960 × 640), cabeçalho 48, linha de destaque 2, rodapé 32,
menu lateral 232, cartões na ordem Entrada → Progresso → Resultados, faixa de atualização. Cores, fontes e raios só
de `padrao-janela.json`; nunca cor ou fonte fixa no código. Para mudar a biblioteca, mude primeiro nos dois
repositórios de identidade (a pasta `padrao/` é idêntica nos dois) e depois copie para todos os apps. Confira as telas
nas duas marcas, tema claro e escuro (capturas do CI).

**Segurança.** Nunca grave segredos, senhas ou tokens no repositório nem na documentação. O código-fonte de
recuperação (FbRecovery, SQL Recovery e os demais repositórios privados) nunca vai para repositório público.

**Com o Gustavo.** Sempre em português; ele não programa, então explique o resultado, não o código. Abra PRs como
rascunho e, a cada etapa, diga claramente quais PRs ele pode mesclar e em que ordem.

### Neste repositório (DriveFlow, Python)
- Produto no site: `driveflow` (`driveflow/marca.py`). Versão: `__version__` em `driveflow/version.py` + CHANGELOG. Tela: PySide6 com a cópia de `marca_ui` na raiz.
- Compilar à mão: `Compilar.bat datarestore|nexotool`. Nexotool: Nuitka (`tools/compilar_nexotool.ps1`); Datarestore: PyInstaller (`DriveFlow.spec`). Python 3.13 no build.
- O `DriveFlow-CSharp` é a futura versão em C#; enquanto não substituir esta, as duas seguem o mesmo comportamento.
