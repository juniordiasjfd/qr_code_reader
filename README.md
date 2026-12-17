# Leitor de QR Code

Programa para Windows que lê QR codes direto da tela. Você seleciona uma área com o mouse, como no recorte de tela do Windows, e o conteúdo do QR code vai para a área de transferência.

Serve para QR codes que aparecem no computador: num PDF, numa página web, num e-mail, numa chamada de vídeo ou numa conversa de chat. Não precisa de celular.

## Recursos

- **Captura de região:** arraste um retângulo sobre o QR code em qualquer monitor.
- **Abrir imagem:** lê o QR code de um arquivo PNG, JPG, BMP, GIF ou WEBP.
- **Colar imagem:** lê o QR code de uma imagem copiada, como um print feito com `Win+Shift+S` ou um arquivo copiado no Explorer.
- **Cópia automática:** o texto lido já vai para a área de transferência (pode ser desligada).
- **Abrir link:** abre no navegador o endereço lido, quando for um link.
- **Vários QR codes de uma vez:** se a área tiver mais de um, todos são lidos.
- **Histórico:** guarda os últimos 10 QR codes lidos, cada um com um botão "Copiar", e continua salvo depois de fechar o programa.
- **Leitura robusta:** o programa tenta várias versões da imagem (ampliada, em preto e branco, invertida) para ler QR codes pequenos, borrados ou claros sobre fundo escuro.
- **Funciona com escala de tela de 125% ou 150%** e com vários monitores.

## Requisitos

- Windows 10 ou 11
- Python 3.9 ou mais recente (testado no 3.11), para rodar a partir do código-fonte

O código foi feito para Windows. Em outros sistemas a captura de tela e a área de transferência podem não funcionar.

## Instalação

```bat
git clone https://github.com/juniordiasjfd/qr_code_reader.git
cd qr_code_reader
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Para rodar:

```bat
python qr_leitor.py
```

### Leitura extra com pyzbar (opcional)

Se instalado, o [pyzbar](https://pypi.org/project/pyzbar/) é usado como segunda tentativa quando o leitor do OpenCV não consegue ler o QR code:

```bat
pip install pyzbar
```

No Windows, o pyzbar pode precisar do [Visual C++ Redistributable 2013](https://www.microsoft.com/download/details.aspx?id=40784) para carregar a DLL do zbar. Sem o pyzbar, o programa funciona normalmente, só sem essa segunda tentativa.

## Como usar

1. Clique em **📷 Capturar região** ou aperte `Ctrl+N`.
2. A janela some e a tela fica escurecida. Arraste um retângulo sobre o QR code.
3. O conteúdo aparece na caixa de texto e já fica copiado.

Para cancelar a captura, aperte `Esc` ou clique com o botão direito.

Se nada for lido, selecione uma área um pouco maior, deixando uma margem em volta do QR code.

### Atalhos

| Tecla | Ação |
|---|---|
| `Ctrl+N` | Capturar região da tela |
| `Ctrl+V` | Ler QR code de uma imagem copiada (fora da caixa de texto) |
| `F1` | Abrir a ajuda |
| `Esc` | Cancelar a captura |

### Histórico

Os últimos 10 QR codes lidos aparecem na parte de baixo da janela:

- **Copiar** copia o texto completo daquele item.
- Um **duplo clique** no texto mostra o item inteiro na caixa principal.
- Se o mesmo QR code for lido de novo, ele sobe para o topo em vez de aparecer duas vezes.
- **Limpar histórico** apaga todos os itens.

O histórico fica salvo em `%APPDATA%\qr_leitor\historico.json`, só no seu computador. Para apagá-lo de vez, use "Limpar histórico" ou apague esse arquivo.

## Gerar o executável (.exe)

Rode o script:

```bat
qr_leitor.bat
```

Ele instala as dependências e o [PyInstaller](https://pyinstaller.org/) (no `.venv`, se existir) e gera um arquivo único, sem janela de console, em:

```
dist\qr_leitor.exe
```

O `.exe` pode ser copiado para outro computador com Windows e usado sem instalar o Python.

Executáveis gerados com o PyInstaller às vezes são marcados por engano por antivírus ou pelo Windows SmartScreen. Se isso acontecer, rode a partir do código-fonte ou gere o executável você mesmo.

## Estrutura do projeto

```
qr_leitor.py       Programa (interface, captura e leitura)
qr_leitor.bat      Gera o executável com o PyInstaller
requirements.txt   Dependências Python
LICENSE            Licença MIT
```

## Dependências

- [OpenCV](https://pypi.org/project/opencv-python/): detecção e leitura do QR code
- [Pillow](https://pypi.org/project/pillow/): captura de tela, área de transferência e imagens
- [NumPy](https://pypi.org/project/numpy/): conversão das imagens para o OpenCV
- Tkinter (já vem com o Python): interface

## Licença

Distribuído sob a licença MIT. Veja o arquivo [LICENSE](LICENSE).
