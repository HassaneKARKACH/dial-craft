#!/usr/bin/env python3
"""Envoie un fichier .iq au Connect IQ Store comme nouvelle version d'une app existante.

Garmin ne publie pas d'API pour cela. Ce script rejoue les appels que fait le
tableau de bord développeur (apps.garmin.com) quand on clique sur
« Upload New Version », connecté avec le compte Garmin du développeur.
Méthode reprise du projet Traceway (NxT-Solutions, licence MIT).

Ces adresses sont internes à Garmin : elles peuvent changer sans prévenir.
Chaque étape vérifie la réponse et s'arrête avec un message clair sinon.
Le compte ne doit pas avoir de validation en deux étapes.

    GARMIN_USERNAME=... GARMIN_PASSWORD=... \\
    python tools/store_upload.py --app-id <identifiant> --check

        Se connecte et vérifie que le compte possède bien l'app. N'envoie rien.

    python tools/store_upload.py --app-id <identifiant> --iq bin/DialCraft.iq --version 1.2.0

        Envoie le fichier comme version 1.2.0, puis attend que la fiche
        l'affiche (le store met quelques minutes). Le reste de la fiche
        (textes, images, « What's New ») n'est pas touché.

<identifiant> est celui de l'adresse de la fiche sur le store :
https://apps.garmin.com/apps/<identifiant>. Ce n'est pas l'id du manifest.

Le script n'affiche jamais le mot de passe, un cookie ou un ticket.
"""

import argparse
import http.cookiejar
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

STORE = "https://apps.garmin.com"
API = STORE + "/api/ciq-developerservices"
# Le tableau de bord passe par la connexion unique de Garmin, puis revient à
# cette adresse avec un ticket qui devient un cookie de session.
SERVICE = STORE + "/api/auth/login?returnTo=%2Fen-US%2Fdeveloper%2Fdashboard"
SIGN_IN = "https://sso.garmin.com/sso/signin?" + urllib.parse.urlencode(
    {"service": SERVICE, "clientId": "APPS_LIBRARY", "embedWidget": "true"}
)
LOCALE = "en-US"
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"


class StoreError(Exception):
    """Une étape n'a pas donné ce que le tableau de bord attend."""


class Store:
    def __init__(self, app_id):
        self.app_id = app_id
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.developer = None

    def request(self, method, url, data=None, headers=None, expect=(200,)):
        request = urllib.request.Request(url, data=data, method=method)
        request.add_header("User-Agent", USER_AGENT)
        for name, value in (headers or {}).items():
            request.add_header(name, value)
        try:
            with self.opener.open(request, timeout=120) as response:
                body = response.read()
                status = response.status
        except urllib.error.HTTPError as error:
            body = error.read()
            status = error.code
        except urllib.error.URLError as error:
            raise StoreError(f"{method} {redact(url)} : pas de réponse ({error.reason}).") from None
        if status not in expect:
            raise StoreError(f"{method} {redact(url)} a répondu {status} : {summary(body)}")
        return status, body

    def sign_in(self, username, password):
        """Se connecte comme le tableau de bord et garde le cookie de session du store."""
        _, page = self.request("GET", SIGN_IN)
        hidden = re.findall(rb'<input[^>]*name="([^"]+)"[^>]*value="([^"]*)"', page)
        fields = {name.decode(): value.decode() for name, value in hidden}
        fields.update({"username": username, "password": password, "embed": "true"})

        _, result = self.request(
            "POST",
            SIGN_IN,
            urllib.parse.urlencode(fields).encode(),
            {"Content-Type": "application/x-www-form-urlencoded", "Origin": "https://sso.garmin.com"},
        )
        ticket = re.search(rb"ticket=([A-Za-z0-9-]+)", result)
        if ticket is None:
            raise StoreError(
                "La connexion à Garmin a échoué. Vérifier GARMIN_USERNAME et GARMIN_PASSWORD, "
                "et que le compte n'a pas de validation en deux étapes."
            )

        self.request("GET", SERVICE + "&ticket=" + ticket.group(1).decode(), expect=(200, 302))
        domains = [cookie.domain.lstrip(".") for cookie in self.jar]
        if not any(domain == "apps.garmin.com" or domain.endswith(".apps.garmin.com") for domain in domains):
            raise StoreError("Garmin a accepté la connexion, mais le store n'a pas ouvert de session.")
        self.developer = self.developer_id()

    def developer_id(self):
        """L'identifiant développeur que le tableau de bord met dans ses adresses."""
        _, body = self.request("GET", API + "/developers", headers={"Accept": "application/json"})
        try:
            user = json.loads(body)
        except ValueError:
            user = None
        if not isinstance(user, dict):
            raise StoreError("Le store n'a pas dit quel compte est connecté.")

        developer = user.get("developer") if isinstance(user.get("developer"), dict) else {}
        candidates = [value for value in list(developer.values()) + list(user.values()) if is_uuid(value)]
        for candidate in candidates:
            query = urllib.parse.urlencode({"locale": LOCALE})
            status, body = self.request("GET", f"{API}/developers/{candidate}/apps?{query}", expect=(200, 400, 403, 404))
            if status == 200 and self.app_id.encode() in body:
                return candidate
        raise StoreError(
            "Ce compte Garmin ne possède pas l'app demandée. Vérifier --app-id "
            "(l'identifiant de l'adresse de la fiche) et le compte utilisé."
        )

    def app(self):
        return f"{API}/developers/{self.developer}/apps/{self.app_id}"

    def json(self, method, url, expect=(200,)):
        _, body = self.request(method, url, headers={"Accept": "application/json"}, expect=expect)
        try:
            return json.loads(body)
        except ValueError:
            return None

    def metadata(self):
        """La fiche telle que le formulaire « Edit Details » la lit."""
        current = self.json("GET", self.app() + "/metadata?isShadowApp=false")
        models = current.get("localizedAppModel") if isinstance(current, dict) else None
        if not isinstance(models, list) or not models:
            raise StoreError(f"La fiche n'a pas la forme attendue (champs : {keys(current)}).")
        return current

    def upload_version(self, package, version):
        """Les deux appels du formulaire : le fichier en dépôt temporaire, puis la version."""
        with open(package, "rb") as handle:
            content = handle.read()

        query = urllib.parse.urlencode({"isNewAppVersion": "true", "appVersion": version, "appId": self.app_id})
        body, boundary = multipart("appBinaryFile", os.path.basename(package), "application/octet-stream", content)
        _, answer = self.request(
            "POST",
            f"{API}/iqFiles/validate?{query}",
            body,
            {"Content-Type": f"multipart/form-data; boundary={boundary}", "Accept": "application/json"},
        )
        try:
            result = json.loads(answer)
        except ValueError:
            result = None
        temp_file = result.get("tempFileId") if isinstance(result, dict) else None
        if not temp_file:
            raise StoreError(f"Le store a refusé le fichier : {summary(answer)}")

        query = urllib.parse.urlencode({"locale": LOCALE, "juniorAppUpdate": "false"})
        self.request(
            "POST",
            f"{self.app()}/version?{query}",
            json.dumps({"tempFileId": temp_file, "appVersion": version}).encode(),
            {"Content-Type": "application/json", "Accept": "application/json"},
            expect=(200, 201, 204),
        )


def multipart(name, filename, content_type, content):
    boundary = "dialcraft" + uuid.uuid4().hex
    head = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode()
    return head + content + f"\r\n--{boundary}--\r\n".encode(), boundary


def keys(value):
    return ", ".join(sorted(value.keys())) if isinstance(value, dict) else type(value).__name__


def shown_version(current):
    """Le numéro de version que la fiche affiche."""
    return current.get("externalAppVersion") if isinstance(current, dict) else None


def is_uuid(value):
    return isinstance(value, str) and re.fullmatch(UUID, value) is not None


def summary(body):
    """Le début d'une réponse, sans rien qui ressemble à un jeton."""
    text = body.decode(errors="replace") if isinstance(body, bytes) else str(body)
    text = re.sub(r"(ticket|token|session|cookie)[=:]\S+", r"\1=…", text, flags=re.I)
    return re.sub(r"\s+", " ", text)[:300]


def redact(url):
    return re.sub(r"ticket=[^&]+", "ticket=…", url)


def main():
    parser = argparse.ArgumentParser(description="Envoie un .iq au Connect IQ Store comme nouvelle version.")
    parser.add_argument("--app-id", required=True, help="identifiant de la fiche sur le store")
    parser.add_argument("--check", action="store_true", help="se connecter et vérifier, sans rien envoyer")
    parser.add_argument("--iq", help="le fichier .iq à envoyer")
    parser.add_argument("--version", help="le numéro de la nouvelle version, X.Y.Z")
    parser.add_argument("--wait", type=int, default=600, help="secondes d'attente au plus pour voir la version sur la fiche")
    arguments = parser.parse_args()

    try:
        app_id = arguments.app_id.strip().lower()
        if not is_uuid(app_id):
            raise StoreError("--app-id n'a pas la forme xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx.")
        if not arguments.check:
            if not arguments.iq or not os.path.isfile(arguments.iq):
                raise StoreError("--iq doit désigner un fichier .iq existant.")
            if not arguments.version or not re.fullmatch(r"\d+\.\d+\.\d+", arguments.version):
                raise StoreError(f"La version « {arguments.version} » n'a pas la forme X.Y.Z.")

        username = os.environ.get("GARMIN_USERNAME", "").strip()
        password = os.environ.get("GARMIN_PASSWORD", "")
        if not username or not password:
            raise StoreError("Définir GARMIN_USERNAME et GARMIN_PASSWORD.")

        store = Store(app_id)
        store.sign_in(username, password)
        print("Connecté : le compte possède bien l'app.")
        current = store.metadata()
        print(f"Fiche lue : version actuelle « {shown_version(current)} ».")
        if arguments.check:
            # Les noms des champs seulement, jamais leurs valeurs : ils aident à comprendre un échec.
            print(f"Champs de la fiche : {keys(current)}.")
            return 0

        store.upload_version(arguments.iq, arguments.version)
        print(f"{os.path.basename(arguments.iq)} accepté par le store comme version {arguments.version}.")

        # Le store n'affiche la nouvelle version qu'après quelques minutes.
        deadline = time.monotonic() + max(arguments.wait, 0)
        while True:
            shown = shown_version(store.metadata())
            if shown == arguments.version:
                print(f"La fiche affiche maintenant la version {arguments.version}.")
                break
            if shown is None:
                print("Le store ne dit pas quelle version il affiche : vérifier la fiche.")
                break
            if time.monotonic() >= deadline:
                print(f"::warning::Le store a accepté le fichier, mais la fiche n'affiche pas encore la version {arguments.version}. La vérifier dans quelques minutes.")
                break
            time.sleep(30)
        return 0
    except StoreError as error:
        print(f"::error::{error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
