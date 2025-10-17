import os
import json
from google import genai
from google.genai import types

# ----------------- KONSTANTES -----------------
CV_FAILI = ["cv1.txt", "cv2.txt", "cv3.txt"]
JD_FAILA_CELŠ = "sample_inputs/jd.txt"
PROMPTA_FAILA_CELŠ = "prompt.md" 
OUTPUT_MATA_CELŠ = "outputs/"

# Nodrošinām, ka eksistē 'outputs' mape
os.makedirs(OUTPUT_MATA_CELŠ, exist_ok=True)

# ----------------- PALĪGFUNKCIJAS -----------------

def lasit_failu(cels):
    """Nolasa visa faila saturu kā teksta virkni."""
    try:
        with open(cels, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        print(f"Kļūda: Fails nav atrasts: {cels}")
        return None

# --- 2. SOLIS: Prompta ģenerēšana ---
def generet_promptu(jd_teksts, cv_teksts):
    """
    Ģenerē pilno prompta tekstu, kas apvieno JD, CV un norādījumus modelim.
    """
    
    # Šis ir JŪSU oriģinālais PROMPTS.
    prompts = f"""
    Tu esi ļoti precīzs un objektīvs HR atbilstības vērtētājs.
    Tavs uzdevums ir salīdzināt doto Darba Aprakstu (Job Description - JD) ar Kandidāta CV, lai noteiktu atbilstības līmeni.
    
    Analīzes rezultātā tu ģenerēsi atbildi strikti un TIKAI JSON formātā.
    Temperaturei jābūt ļoti zemai (≤ 0.3) precizitātei.
    
    DARBA APRAKSTS (JD):
    ---
    {jd_teksts}
    ---
    
    KANDIDĀTA CV:
    ---
    {cv_teksts}
    ---
    
    Lūdzu, aizpildi šo JSON struktūru, ņemot vērā tikai latviešu valodu:
    {{
     "match_score": 0-100,
     "summary": "Īss apraksts (2-3 teikumi), cik labi CV atbilst JD, norādot galvenos iemeslus.",
     "strengths": [
     "Galvenās prasmes/pieredze no CV, kas atbilst JD (piemēram: '3 gadu pieredze Python izstrādē')",
     "Vēl viens piemērs..."
     ],
     "missing_requirements": [
     "Svarīgas JD prasības, kas CV nav redzamas (piemēram: 'Pieredze ar AWS vai Azure mākoņpakalpojumiem')",
     "Vēl viens piemērs..."
     ],
     "verdict": "strong match | possible match | not a match"
    }}
    """
    return prompts

def saglabat_promptu(prompts):
    """Saglabā promptu failā prompt.md, kā prasa 2. solis."""
    with open(PROMPTA_FAILA_CELŠ, 'w', encoding='utf-8') as f:
        f.write(prompts)


# --- 3. un 4. SOLIS: Gemini izsaukums un JSON saglabāšana ---
def izsaukt_gemini_un_saglabat_json(client, prompts, cv_fails):
    """Izsauc Gemini API un saglabā rezultātu JSON failā."""
    
    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompts,
            config=types.GenerateContentConfig(
                temperature=0.3,
                response_mime_type="application/json", 
                response_schema=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "match_score": types.Schema(type=types.Type.INTEGER),
                        "summary": types.Schema(type=types.Type.STRING),
                        "strengths": types.Schema(type=types.Type.ARRAY, items=types.Schema(type=types.Type.STRING)),
                        "missing_requirements": types.Schema(type=types.Type.ARRAY, items=types.Schema(type=types.Type.STRING)),
                        "verdict": types.Schema(type=types.Type.STRING)
                    }
                )
            )
        )
        
        try:
            rezultats_json = json.loads(response.text)
        except json.JSONDecodeError as e:
            print(f"Kļūda dekodējot JSON atbildi no modeļa: {e}")
            return None

        # 4. SOLIS: Saglabājam JSON
        json_fails = cv_fails.replace(".txt", ".json")
        json_celš = os.path.join(OUTPUT_MATA_CELŠ, json_fails)
        
        with open(json_celš, 'w', encoding='utf-8') as f:
            json.dump(rezultats_json, f, indent=4, ensure_ascii=False)
        
        print(f"   --> JSON atbilde saglabāta: {json_celš}")
        return rezultats_json

    except Exception as e:
        print(f"Kļūda izsaucot Gemini API {cv_fails}: {e}")
        return None

# --- 5. SOLIS: Pārskata ģenerēšana ---
def generet_parskatu(data, cv_fails):
    """
    Ģenerē īsu Markdown pārskatu no JSON datiem.
    """
    
    parskata_teksts = f"""
# 📄 CV Atbilstības Novērtējums: {cv_fails}

## 📊 Galvenie Rādītāji
* **Atbilstības Rādītājs (Match Score):** {data.get('match_score', 'N/A')}/100
* **Verdikts:** **{data.get('verdict', 'N/A').upper()}**

---

## 📝 Kopsavilkums
{data.get('summary', 'Nav kopsavilkuma.')}

---

## ✅ Stiprās Puses (Strengths)
* **Galvenās Prasmes/Pieredze, kas ATBILST JD:**
"""
    
    strengths = data.get('strengths', [])
    if strengths:
        parskata_teksts += "\n".join([f"* {s}" for s in strengths])
    else:
        parskata_teksts += "* Nav skaidri definētu stipro pušu."

    parskata_teksts += "\n\n---\n\n"

    parskata_teksts += """
## ⚠️ Trūkstošās Prasības (Missing Requirements)
* **Svarīgas JD prasības, kas NAV redzamas CV:**
"""
    
    missing = data.get('missing_requirements', [])
    if missing:
        parskata_teksts += "\n".join([f"* {m}" for m in missing])
    else:
        parskata_teksts += "* Visas svarīgās prasības šķiet nodrošinātas."

    # Saglabājam Markdown failu
    md_fails = cv_fails.replace(".txt", "_report.md")
    md_celš = os.path.join(OUTPUT_MATA_CELŠ, md_fails)

    with open(md_celš, 'w', encoding='utf-8') as f:
        f.write(parskata_teksts)
    
    print(f"   --> Pārskats saglabāts: {md_celš}")

# ----------------- Galvenā Funkcija -----------------

def vertet_cv_projekts():
    """Galvenā funkcija, kas vada visu CV vērtēšanas procesu."""

    jd_teksts = lasit_failu(JD_FAILA_CELŠ)
    if not jd_teksts:
        return

    try:
        client = genai.Client()
    except Exception as e:
        print(f"Kļūda inicializējot Gemini klientu: Pārbaudiet API atslēgu. {e}")
        return

    for cv_fails in CV_FAILI:
        cv_cels = f"sample_inputs/{cv_fails}"
        cv_teksts = lasit_failu(cv_cels)
        if not cv_teksts:
            continue

        print(f"\n--- Apstrādājam {cv_fails} ---")

        # 2. SOLIS: Prompt ģenerēšana un saglabāšana
        pilnais_prompts = generet_promptu(jd_teksts, cv_teksts)
        saglabat_promptu(pilnais_prompts) # Tas izveido/atjaunina prompt.md

        # 3. UN 4. SOLIS: Gemini izsaukums un JSON saglabāšana
        rezultats_json = izsaukt_gemini_un_saglabat_json(
            client, pilnais_prompts, cv_fails
        )
        
        # 5. SOLIS: Pārskata ģenerēšana
        if rezultats_json:
            generet_parskatu(rezultats_json, cv_fails)

    print("\n✅ Visu CV apstrāde pabeigta!")

if __name__ == "__main__":
    vertet_cv_projekts()