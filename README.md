# BioProject-WFlet - Brazil | PT-BR
Essa ação foi impulsionada pela possível maior facilidade de criação de um aplicativo totalmente desktop. Este é um novo aplicativo com Flet para fazer a GUI do BioToEducation

# Colaboration
Esse trabalho é fruto de uma mentoria da professora Anna Carolina Mendes, e do meu esforço e curiosidade em aprender.

# Goals
Nosso objetivo é tornar mais acessível e dinâmico o aprendizado de alterações e processos genéticos por meio da bioinformática, tendo em vista que os atuais softwares da indústria não são tão palpáveis para o estudo dentro de uma sala de aula do ensino médio, e que nem todas as escolas públicas, e até mesmo, algumas particulares, possuem condições de ministrar uma aula com tais aplicações, devido às suas complexidades e valores para terem a licença da aplicação, sem contar com a falta de estrutura para efetivamente realizar o ensino.

## Versão 2.0

A versão 2.0 reescreve o app no **Flet 1.1.4** com foco em desempenho, correção de erros e publicação para computador e celular.

**O que mudou**
- Algoritmo em Python puro (sem Biopython) e com cache: trocar de tela não reprocessa os arquivos.
- **Transcrição corrigida:** o mRNA agora é a fita codificante com T→U (os arquivos do NCBI trazem a fita codificante). A fita molde complementar também é exibida, para fins didáticos.
- **Tradução e comparação de proteínas corrigidas.** Antes, o app traduzia a própria string de proteínas.
- Comparar genes do mesmo tamanho não trava mais o app.
- Escolha de qual registro usar quando o arquivo FASTA tem vários (antes, só o último era usado, sem aviso).
- Conexão única e reaproveitada com o MongoDB. A lista de arquivos não baixa mais o conteúdo de todos eles.
- Busca no NCBI com limite de ritmo e novas tentativas, para evitar o erro 429 em sala de aula. Permite baixar o FASTA ou usá-lo direto como gene A/B.
- Layout responsivo: menu lateral no computador e menu deslizante no celular.
- **Modo offline:** tudo funciona sem conta, exceto o envio de arquivos para o banco.
- A senha do banco **saiu do código**: agora fica num arquivo `.env`, ignorado pelo Git.

## Configuração do banco de dados

Copie `BTE/.env.example` para `BTE/src/.env` e preencha `BTE_MONGO_URI`. Sem esse arquivo, o app funciona no modo offline.

> ⚠️ Se `src/.env` existir na hora do build, ele vai junto no executável ou no app, e qualquer pessoa com o arquivo consegue extrair a senha. Use um usuário do MongoDB com permissão só no banco `usuarios`.

## Rodar em desenvolvimento

```bash
cd BTE
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
cd src
python main.py
```

Testes: `cd BTE && python -m pytest`

## Gerar o executável (Windows)

```powershell
cd BTE
powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1
```

Gera `BTE/dist/BioToEducation.exe`, um arquivo único que não precisa de Python instalado. A primeira abertura em cada computador demora um pouco mais.

Para um instalador "nativo" (pasta com `.exe` e DLLs, inicia mais rápido), use `flet build windows`. Ele exige o Visual Studio com a carga de trabalho **Desktop development with C++**.

## Android e iOS

O projeto já está pronto para o `flet build` (veja `BTE/pyproject.toml`):

```bash
cd BTE
flet build apk      # Android, para instalar direto (o Flet baixa Flutter, JDK e Android SDK sozinho)
flet build aab      # Android, para publicar na Google Play
flet build ipa      # iOS: só funciona num Mac com Xcode
```

- **Google Play:** conta de desenvolvedor (taxa única de US$ 25) e o `.aab` assinado com uma chave de upload.
- **App Store:** Mac com Xcode, Apple Developer Program (US$ 99/ano) e certificados/perfis de assinatura.

## Contact

If you have any solutions or suggestions to improve this application, or simply want to get in touch, you can write to rebellopuc@gmail.com. This project was made by a high school student who intends to continue using this application. If you have any problems establishing connections with the application, send me a message and I can try to solve this problem so you can explore the application better.

### Final considerations

This project was a high school research project that focuses on the social impacts of the Fundação Osorio school and other schools around the world. Thank you for your attention. I hope to make more updates or to make a new, better and multiplatform version of this application.

  **_"A inclusão acontece quando se aprende com as diferenças e não com as igualdades" - [Paulo Freire - Brazilian Educator](https://pt.wikipedia.org/wiki/Paulo_Freire)_**
