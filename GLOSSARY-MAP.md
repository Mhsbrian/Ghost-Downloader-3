# Glossary Map

## Contexts

- [Ghost Downloader](./GLOSSARY.md): the desktop app and the shared business engine
- [Browser Extension](./browser_extension/GLOSSARY.md): captures page resources and sends them to the desktop app
- Compose (`android/GLOSSARY.md`): the Android client. It lives in the private Android repository and is not part of this one

## Relationships

- **Browser Extension → Ghost Downloader**: shares the definitions of Resource and Task Options
- **Compose → Ghost Downloader**: inherits the whole domain language and adds only Android-specific terms
