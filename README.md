# 🐳 Meme Generator (Docker)

Spletna aplikacija za izdelavo memov. Uporabnik naloži sliko, vpiše zgornji in spodnji tekst,
aplikacija pa vrne novo sliko s tekstom v klasičnem meme formatu (bele črke s črno obrobo).

Aplikacija je narejena za zagon v **Docker** kontejnerju.

## Tehnologije

| Del | Tehnologija |
|---|---|
| Jezik | Python 3.12 |
| Spletni okvir | Flask |
| Obdelava slik | Pillow |
| Kontejnerizacija | Docker, Docker Compose |
| CI | GitHub Actions (preveri `docker build` ob vsakem pushu) |

## Kako poteka obdelava

1. **Prejem datoteke** – brskalnik pošlje HTML obrazec (`multipart/form-data`) na `POST /generate`.
   Flask prebere sliko (`request.files`) in oba teksta (`request.form`).
2. **Obdelava** – Pillow odpre sliko, jo po potrebi zasuka (EXIF) in pomanjša (največ 1200 px širine),
   nato izračuna največjo velikost pisave, pri kateri tekst še pade v sliko, ga razdeli v vrstice
   in ga nariše na vrh in dno slike (bela barva, črna obroba).
3. **Vrnitev slike** – slika se shrani v pomnilnik (JPEG), zakodira v base64 in prikaže na strani z rezultatom.
   Na disk se nič ne shranjuje.

## Zagon z Dockerjem

Potrebuješ nameščen [Docker Desktop](https://www.docker.com/products/docker-desktop/).

```bash
# 1. Prenesi projekt
git clone https://github.com/WhiteBread3000/meme-generator.git
cd meme-generator

# 2. Zgradi Docker sliko (image)
docker build -t meme-generator .

# 3. Zaženi kontejner
docker run -p 5000:5000 meme-generator
```

Odpri brskalnik na **http://localhost:5000**.

Na vrhu strani je modra vrstica z napisom *"Aplikacija teče v Docker kontejnerju"* in ID kontejnerja,
ki je enak ID-ju v izpisu `docker ps`.

### Zagon z Docker Compose

```bash
docker compose up --build
```

Ustavitev: `Ctrl + C` ali `docker compose down`.

### Uporabni ukazi

```bash
docker ps                     # seznam kontejnerjev, ki tečejo
docker logs <id-kontejnerja>  # izpis (log) aplikacije
docker stop <id-kontejnerja>  # ustavi kontejner
docker images                 # seznam slik (images)
```

## Struktura projekta

```
meme-generator/
├── app.py                 # Flask aplikacija in obdelava slike (Pillow)
├── requirements.txt       # Python knjižnice
├── templates/             # HTML predloge (obrazec, rezultat)
├── static/style.css       # izgled strani
├── Dockerfile             # navodila za gradnjo Docker slike
├── docker-compose.yml     # zagon z Docker Compose
├── .dockerignore          # datoteke, ki ne gredo v sliko
└── .github/workflows/     # GitHub Actions (preverjanje docker build)
```

## Okoljske spremenljivke

| Spremenljivka | Privzeto | Opis |
|---|---|---|
| `PORT` | `5000` | Port, na katerem posluša Flask |
| `RUNNING_IN_DOCKER` | `1` (v Dockerfile) | Označi, da aplikacija teče v Dockerju |
