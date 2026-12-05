"""Pont vers Geneanet. À compléter avec le client de geneanet_export.

search(me) reçoit un dict : id, given, sur, by (année naissance), bp (lieu naissance),
dy, dp, father=(prénom,nom), mother, spouses=[(prénom,nom)].
Il doit renvoyer une liste de dicts :
  {"given","sur","by","dy","bp","dp","father":(prénom,nom),"mother":(prénom,nom),
   "spouse":(prénom,nom),"url":"https://gw.geneanet.org/…?p=…&n=…&oc=…"}
Les champs inconnus peuvent être omis : ils sont ignorés dans le score.
"""
def search(me):
    raise NotImplementedError(
        "Branchez ici search_persons()/get_person() de geneanet_export, "
        "puis convertissez chaque résultat dans le format ci-dessus.")
