# 🎧 Em call

> **Projeto feito 100% em vibe coding (vibecode).** Todo o código próprio do Em call foi criado com o Codex, a partir de instruções em linguagem natural, testes e ajustes. As bibliotecas e imagens de terceiros estão nos [créditos](#créditos).

**Mostre que você está em uma chamada no Discord sem enviar um convite.** O Em call é um aplicativo para **Windows e Linux** que coloca uma atividade no seu perfil quando detecta uma chamada e a remove quando você sai. Seus amigos podem ver o aviso mesmo fora do servidor, conforme as configurações de privacidade do Discord.

**[Baixar para Windows x64](https://github.com/SonicG21/em-call/releases/latest/download/Em-call-Windows-x64.exe)** · **[Baixar para Linux](https://github.com/SonicG21/em-call/releases/latest/download/Em-call.pyz)** · [Guia de instalação](#o-que-instalar) · [Como usar](#como-usar)

<p align="center">
  <img src="docs/painel.png" width="42%" alt="Painel com contador de chamada e botão para ocultar a chamada atual">
  <img src="docs/personalizar.png" width="47%" alt="Editor da atividade com imagem de lua e um pequeno coração">
</p>

## O que dá para personalizar

- Edite o nome da atividade, a descrição e o texto complementar.
- Escolha uma das seis imagens, use um link HTTPS público, adicione uma legenda ou um ícone pequeno.
- Selecione **Ouvindo**, **Jogando** ou **Assistindo** e escolha qual texto aparece na lista de amigos.
- Mostre ou esconda o contador. Mudar o visual durante uma chamada preserva o tempo.
- Oculte só a chamada atual ou pause todos os avisos.

## O que instalar

Para os dois sistemas, instale e abra o [Discord oficial para desktop](https://discord.com/download). O Em call não precisa de bot, token da conta ou acesso ao servidor. A versão de navegador e o celular não são compatíveis.

**Usa o Discord Phoenix?** Atualize o Em call para a versão **2.1.1** ou mais recente. Não precisa voltar ao Discord clássico. A correção foi confirmada em uma chamada real no CachyOS com PipeWire. No Windows, o reconhecimento de `discord-phoenix.exe` foi testado no Wine com o cliente simulado.

| Sistema | Arquivo | Requisitos |
| --- | --- | --- |
| [Windows 10 ou 11 x64](#windows) | `Em-call-Windows-x64.exe` | Discord de desktop com acesso ao microfone. O executável já inclui o Python e as bibliotecas. |
| [Linux](#linux) | `Em-call.pyz` | Python 3.12 ou mais recente, GTK 3, bandeja de aplicativos e áudio compatível com PulseAudio. Veja os pacotes abaixo. |

## Windows

1. [Baixe o Em-call-Windows-x64.exe](https://github.com/SonicG21/em-call/releases/latest/download/Em-call-Windows-x64.exe). Salve em uma pasta onde pretende mantê-lo.
2. Abra o arquivo com dois cliques usando sua conta normal. O arquivo é portátil e não tem assinatura digital. O Windows pode exibir um aviso de editor desconhecido.
3. Clique em **Personalizar atividade** e salve suas escolhas. Para abrir o app automaticamente ao entrar na sua conta, ative **Iniciar com o Windows**. A opção vem desligada e cria um atalho na pasta de inicialização do usuário.
4. Feche a janela para deixar o app na bandeja. Clique no ícone de fone ao lado do relógio ou abra o executável outra vez para voltar ao painel.

<details>
<summary>Ver o editor de fotos no Windows</summary>

![Aba Foto com a prévia de uma lua e um coração no Em call para Windows, em teste no Wine](docs/personalizar-windows.png)

</details>

**Atualizar ou remover.** Para atualizar, clique em **Sair** e substitua o arquivo na mesma pasta. Se for mover o programa, desative a inicialização e ative de novo no novo local. Para remover, desative **Iniciar com o Windows**, clique em **Sair** e apague o executável. Se quiser apagar as preferências, remova também `%LOCALAPPDATA%\EmCall\opcoes.json`.

**Limite da detecção.** O Em call identifica quando o Discord está usando o microfone. Se o cliente liberar o microfone ao silenciar ou ensurdecer, o aviso pode desaparecer antes de a chamada terminar. O teste de voz do próprio Discord pode ativar o aviso. A primeira versão de Windows foi testada no Wine, com o Discord simulado. Ainda falta confirmar uma chamada real no Windows.

## Linux

Use uma sessão gráfica com bandeja de aplicativos e PulseAudio ou PipeWire com suporte a PulseAudio. O app foi testado no CachyOS com KDE Plasma, PipeWire e Python 3.14.

No Phoenix com PipeWire, mantenha o serviço de compatibilidade `pipewire-pulse` ativo. O Em call associa a captura de voz ao processo do Phoenix. Um som de notificação ou a reprodução de um vídeo, por si só, não ativa o aviso. Se o Discord liberar o microfone, o aviso pode desaparecer durante a chamada.

| Dependência | Para que serve |
| --- | --- |
| Python 3.12 ou mais recente | Executar o programa |
| PyGObject, GTK 3, GLib com GLibUnix, GdkPixbuf e librsvg | Exibir o painel, as imagens e os controles |
| Ayatana AppIndicator 3 | Colocar o ícone de fone na bandeja |
| libpulse | Detectar a atividade de voz do cliente de desktop |
| Pillow | Mostrar a prévia de fotos por link |
| Certificados do sistema | Verificar conexões HTTPS das prévias |

As bibliotecas Python `customrp-core` e `pulsectl` já vêm no pacote. Para usar o pacote, você não precisa instalar nada pelo `pip`.

### Arch Linux e CachyOS

Abra um terminal e instale os pacotes que faltarem.

```bash
sudo pacman -S --needed python python-gobject gtk3 glib2 gdk-pixbuf2 librsvg libayatana-appindicator libpulse python-pillow ca-certificates
```

Se você ainda não tiver o Discord para desktop, instale-o pelo gerenciador de pacotes.

```bash
sudo pacman -S --needed discord
```

### Debian 13 e Ubuntu 24.04

Os nomes dos pacotes mudam nessas distribuições. Estes comandos usam as listas de pacotes do [Debian](https://packages.debian.org/trixie/gir1.2-ayatanaappindicator3-0.1) e do [Ubuntu](https://packages.ubuntu.com/noble/gir1.2-ayatanaappindicator3-0.1). A execução nessas duas distribuições ainda não foi testada.

```bash
sudo apt update
sudo apt install python3 python3-gi python3-pil gir1.2-glib-2.0 gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 librsvg2-common libpulse0 ca-certificates
```

Instale também o cliente de desktop pelo [site do Discord](https://discord.com/download). Se você usa GNOME, verifique se o ambiente exibe ícones AppIndicator.

### Como instalar o Em call

**Pelo arquivo pronto para Linux**

1. Baixe o [arquivo Em-call.pyz da versão mais recente](https://github.com/SonicG21/em-call/releases/latest/download/Em-call.pyz).
2. Abra o terminal na pasta onde o arquivo foi salvo. Se você baixou o arquivo em Downloads, use `cd ~/Downloads`.
3. Execute o comando abaixo com sua conta normal, sem `sudo`.

```bash
python3 -I Em-call.pyz --install --autostart
```

Abra **Em call** pelo menu de aplicativos. A opção `--autostart` inicia o app nas próximas sessões. Para começar só quando quiser, omita essa opção ou desative **Iniciar com o sistema** no painel.

**Pelo código-fonte no Linux**

Escolha **Code → Download ZIP**, extraia o arquivo e abra um terminal na pasta que contém `build.py`. Esses comandos geram o mesmo programa e o instalam para o usuário atual.

```bash
python3 build.py
python3 -I Em-call.pyz --install --autostart
```

A instalação fica em `~/.local/share/em-call`. Para atualizar, saia do programa pelo ícone de fone, instale a nova versão e abra o app novamente. As preferências ficam em `~/.config/em-call/opcoes.json`.

## Como usar

1. Abra o Discord no computador. Em **Configurações de usuário → Privacidade da atividade**, confira se o compartilhamento está ligado para as pessoas que devem ver seu aviso.
2. Abra **Em call → Personalizar atividade**.
3. Em **Texto**, preencha o nome e, se quiser, a descrição e o complemento. Experimente `Call da madrugada`, `Em uma chamada` e `Volto daqui a pouco`.
4. Em **Foto**, escolha uma imagem pronta ou cole um link HTTPS direto para uma imagem pública. Clique em **Ver foto** para conferir. Você também pode adicionar uma legenda e um ícone pequeno.
5. Em **Exibição**, selecione o tipo de atividade e o texto que deve aparecer na lista de amigos. Clique em **Salvar atividade**. Para reverter, use **Restaurar padrão** e salve.
6. Entre em uma chamada no cliente de desktop. No modo automático, o aviso aparece em alguns segundos e sai quando a chamada termina. Você pode editar a atividade durante a call.

| Quero… | O que fazer |
| --- | --- |
| Esconder apenas a chamada atual | Clique em **Ocultar esta call**. No modo automático, a próxima volta a aparecer. |
| Escolher quais chamadas mostrar, inclusive no PV | Desative **Mostrar novas calls automaticamente**. Use **Mostrar esta call** quando quiser. |
| Parar a detecção | Clique em **Pausar aviso**. A pausa continua até você clicar em **Retomar aviso**. |
| Tirar o tempo do perfil | Desative **Mostrar duração**. |
| Deixar o app em segundo plano | Feche a janela. Para voltar, use o ícone de fone na bandeja ou o menu de aplicativos. |
| Encerrar ou remover | Use **Sair** para encerrar. No Windows, siga as [instruções de remoção](#windows). No Linux, abra **Como funciona → Desinstalar Em call** e confirme. |

## Se o aviso não aparecer

- **O painel fica em “Aguardando chamada”** — abra o cliente oficial de desktop e confira se o som funciona. No Windows, confira se o Discord tem permissão para usar o microfone e se o dispositivo de entrada está ativo. No Linux, se tiver o utilitário `pactl`, rode `pactl info` para verificar a conexão com o servidor de áudio.
- **O painel mostra “Chamada oculta”** — clique em **Mostrar esta call** ou ligue a exibição automática.
- **O aviso aparece no painel, mas os amigos não veem** — confira a [privacidade da atividade](https://support.discord.com/hc/pt-br/articles/7931156448919) e se você está visível no Discord.
- **A foto não carrega** — confira se o link abre a imagem sozinha, sem login ou redirecionamento. Para testar a prévia, use PNG, JPG, GIF ou WebP de até 5 MB.

## Privacidade e limites

O aplicativo usa os metadados de voz do sistema de som. Ele não grava áudio, não lê mensagens e não pede senha ou token da conta. A conexão com o Discord usa o [Rich Presence local](https://docs.discord.com/developers/discord-social-sdk/development-guides/setting-rich-presence) do cliente de desktop identificado pelo sistema de áudio. A atividade não oferece botão de entrada nem altera as permissões de canais.

- A detecção não distingue uma chamada privada de uma chamada em servidor. O aplicativo não coleta o nome do servidor ou dos participantes. O texto que você digitar será usado nas chamadas exibidas.
- O contador parte da detecção. O teste de microfone também pode acionar o aviso. Chamadas no navegador ou celular não são detectadas. Trocas muito rápidas podem ser consideradas a mesma chamada.
- Para fotos, use um link público direto e estável. **Ver foto** consulta o endereço informado a partir do seu computador. Ao publicar, a URL da imagem é enviada ao Discord. Evite links com senhas ou dados particulares. A prévia de GIF mostra um quadro.
- O Discord controla a apresentação final do cartão. O nome e a descrição podem aparecer em posições diferentes da prévia.

## Desenvolvimento

O modelo de atividade, as preferências e o envio ao Discord ficam em `app/`. O código de Windows fica em `windows/`. Os testes usam um Discord simulado e não alteram a atividade da sua conta.

### Gerar o executável de Windows

Só para quem quiser compilar. Use Python 3.13 x64 para Windows com Tcl/Tk. Na raiz do projeto, execute no PowerShell.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r windows\requirements.txt
.\.venv\Scripts\python.exe windows\test_windows.py
.\.venv\Scripts\python.exe windows\build_windows.py
Start-Process -FilePath .\dist\Em-call-Windows-x64.exe -ArgumentList "--diagnostico" -Wait -PassThru
```

O resultado fica em `dist\Em-call-Windows-x64.exe`. O modo `--diagnostico` abre o painel e as três abas do editor e encerra sem publicar uma atividade. A inicialização automática está disponível ao executar o `.exe`.

### Testar no Linux

O script `build.py` usa o módulo `zipapp` do Python. Para verificar o código, instale as dependências da sua distribuição e rode os testes na raiz do projeto.

```bash
PYTHONPATH=app python3 -B -m unittest discover -s . -p 'test_*.py' -v
```

| Comando | Função |
| --- | --- |
| `./Em-call.pyz --personalizar` | Abrir o editor |
| `./Em-call.pyz --status` | Consultar o estado local |
| `./Em-call.pyz --pause` | Pausar a detecção |
| `./Em-call.pyz --resume` | Retomar a detecção |
| `./Em-call.pyz --quit` | Encerrar o programa |

### Créditos

As duas versões incluem [customrp-core 0.1.2](https://github.com/KeiraOMG0/customrp-core). O Linux também inclui [pulsectl 24.12.0](https://github.com/mk-fg/python-pulse-control). Ambos têm licença MIT. O executável de Windows é gerado com PyInstaller e inclui Python, Tcl/Tk e Pillow. O simulador em `test_support.py` adapta a importação do projeto customrp-core. As seis imagens são do [Noto Emoji](https://github.com/googlefonts/noto-emoji). Os avisos e as licenças de terceiros estão em [app/licenses](app/licenses/).

Projeto independente, sem vínculo com o Discord.

## Licença

O código próprio do Em call está disponível sob a [licença MIT](LICENSE). Você pode usar, modificar e distribuir o código, inclusive em projetos comerciais, sem pedir autorização. Ao distribuir cópias ou partes substanciais do código, mantenha o aviso de direitos autorais e o texto da licença.

As bibliotecas, as imagens e os trechos de terceiros mantêm suas [licenças e créditos originais](app/licenses/).
