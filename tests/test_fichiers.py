"""Tests de la lecture des fichiers déposés sur le site : les PDF et Word sont fabriqués ici, en mémoire."""
import io
import zipfile

import pytest

from veille_jo.fichiers import FichierIllisible, decouper_textes, extraire_texte, lire_fichier

EXTRAIT_JO = """JOURNAL OFFICIEL DE LA RÉPUBLIQUE DE DJIBOUTI
SOMMAIRE
Décret n° 2026-216/PRE portant attribution au FDED d'une dotation ........ 12
PARTIE OFFICIELLE
Décret n° 2026-216/PRE portant attribution au Fonds de Développement
Économique de Djibouti (FDED) d'une dotation destinée à l'entrepreneuriat des jeunes.
LE PRÉSIDENT DE LA RÉPUBLIQUE, CHEF DU GOUVERNEMENT
VU La Constitution du 15 septembre 1992 ;
VU le
Décret n° 2017-053/PR/MID du 02 février 2017 portant organisation du ministère ;
DÉCRÈTE
Article 1er : Le présent décret attribue au FDED une dotation destinée à soutenir l'entrepreneuriat des jeunes.
Article 2 : Le présent décret sera publié au Journal officiel.
Fait à Djibouti, le 10 décembre 2026
Ismaïl Omar Guelleh
Arrêté n° 2026-1102/PR/MS portant organisation
des centres de santé communautaires.
LE MINISTRE DE LA SANTÉ
ARRÊTE
Article 1er : Les centres de santé communautaires assurent les soins de santé primaires et la vaccination.
Article 2 : Le présent arrêté sera publié au Journal officiel."""


def docx(texte):
    """Un document Word minimal : un paragraphe <w:p> par ligne."""
    corps = "".join(f"<w:p><w:r><w:t xml:space=\"preserve\">{l.replace('&', '&amp;')}</w:t></w:r></w:p>"
                    for l in texte.split("\n"))
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", f'<w:document xmlns:w="w"><w:body>{corps}</w:body></w:document>')
    return tampon.getvalue()


def pdf(lignes):
    """Un PDF minimal d'une page, en police standard (pas de bibliothèque nécessaire pour l'écrire)."""
    echap = [l.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for l in lignes]
    flux = ("BT /F1 10 Tf 40 800 Td 14 TL " + " ".join(f"({l}) Tj T*" for l in echap) + " ET").encode("cp1252")
    objets = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
              b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> "
              b"/Contents 5 0 R >>",
              b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
              b"<< /Length %d >>\nstream\n" % len(flux) + flux + b"\nendstream"]
    sortie, positions = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objets, 1):
        positions.append(len(sortie))
        sortie += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    debut_xref = len(sortie)
    sortie += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objets) + 1)
    sortie += b"".join(b"%010d 00000 n \n" % p for p in positions)
    sortie += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objets) + 1, debut_xref)
    return bytes(sortie)


def test_un_extrait_du_jo_donne_ses_deux_textes():
    textes = decouper_textes(EXTRAIT_JO)
    assert [t["titre"][:22] for t in textes] == ["Décret n° 2026-216/PRE", "Arrêté n° 2026-1102/PR"]
    # le titre sur deux lignes est recollé ; le sommaire et la référence « VU le Décret n° 2017-053 » sont ignorés
    assert textes[0]["titre"].endswith("destinée à l'entrepreneuriat des jeunes.")
    assert textes[1]["titre"] == "Arrêté n° 2026-1102/PR/MS portant organisation des centres de santé communautaires."
    # le corps commence à l'article 1er, comme les textes du site sur lesquels le modèle a appris
    assert all(t["texte"].startswith("Article 1er :") for t in textes)
    assert "VU" not in textes[0]["texte"] and "Ismaïl Omar Guelleh" in textes[0]["texte"]


def test_word():
    textes = lire_fichier("extrait.docx", docx(EXTRAIT_JO))
    assert len(textes) == 2 and textes[1]["texte"].startswith("Article 1er : Les centres de santé")


def test_pdf():
    textes = lire_fichier("jo.pdf", pdf(EXTRAIT_JO.split("\n")))
    assert [t["titre"][:22] for t in textes] == ["Décret n° 2026-216/PRE", "Arrêté n° 2026-1102/PR"]
    assert "entrepreneuriat des jeunes" in textes[0]["texte"]


def test_pdf_scanne_refuse_avec_un_message_clair():
    with pytest.raises(FichierIllisible, match="scan"):
        extraire_texte("scan.pdf", pdf([]))


def test_fichier_texte_sans_titre_reconnu():
    texte = "Note sur la campagne de vaccination\nLa campagne de vaccination contre la rougeole commence en janvier."
    assert lire_fichier("note.txt", texte.encode("cp1252")) == [
        {"titre": "Note sur la campagne de vaccination",
         "texte": "La campagne de vaccination contre la rougeole commence en janvier."}]


def test_formats_refuses():
    with pytest.raises(FichierIllisible, match="Format"):
        extraire_texte("image.png", b"\x89PNG....")
    with pytest.raises(FichierIllisible, match="Word"):
        extraire_texte("faux.docx", b"pas une archive")
    with pytest.raises(FichierIllisible, match="volumineux"):
        extraire_texte("gros.txt", b"a" * (10 * 1024 * 1024 + 1))


def test_page_du_site_imprimee_en_pdf():
    """Un texte de journalofficiel.dj imprimé depuis le navigateur : menu, informations de publication, bas de page."""
    page = ("NOUS CONTACTER\nRechercher ...\n"
            "Décret n° 2026-216/PRE portant attribution au Fonds de\nDéveloppement Économique de Djibouti (FDED).\n"
            "Mesure: Générale Date de Publication: 13/12/2026\nÉdition n° 21 du 15/11/2026\n"
            "LE PRÉSIDENT DE LA RÉPUBLIQUE, CHEF DU GOUVERNEMENT\nVU La Constitution du 15 septembre 1992 ;\n"
            "Article 1 : Objet\nLe présent décret attribue une dotation au FDED pour l'entrepreneuriat des jeunes.\n"
            "Fait à Djibouti, le 04 Novembre 2026\nISMAÏL OMAR GUELLEH\n"
            "Informations légales\nMentions légales\nPolitique de confidentialité\n© 2026")
    [t] = lire_fichier("page.pdf", pdf(page.split("\n")))
    assert t["titre"] == "Décret n° 2026-216/PRE portant attribution au Fonds de Développement Économique de Djibouti (FDED)."
    assert t["texte"].startswith("Article 1 : Objet") and t["texte"].endswith("ISMAÏL OMAR GUELLEH")
