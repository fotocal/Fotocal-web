# -*- coding: utf-8 -*-
"""/coach-kal-ia/ (ES) and /en/coach-kal-ai/ (EN): what Coach Kal is and
is not. The app links here under every Coach answer, so the two URLs are
fixed (owner, 7 Dec 2026); tools/build_site.py LOCALIZED_PATHS gives the
English page its own slug.

Same template as /metodologia/ (gen_pages.article + page). No results
claims, no medical advice. App wording checked in the app repo
(fotocal/fotocal, src/i18n/locales): each Coach answer has «Reportar» →
«Informar de esta respuesta»; Ajustes → «Ayuda y comentarios» → «Enviar sugerencias»
(owner, 7 Dec 2026: the label in app 2.1.3 / 2.1.4). Data: the privacy policy (§2.6, OpenAI as the
AI processor, ratings kept 90 days)."""
import gen_dishes as GD
from gen_pages import LANGS, article, crumbs_html, crumbs_ld, ld_block, page, write, check

PATH = "coach-kal-ia/"
UPDATED = "2026-12-07"   # corrections the same day: summary box, emergency numbers, report steps
SITE = GD.SITE
EMAIL = "fotocal.app@gmail.com"    # owner's request: the contact email on this page

META = {"es": {"title": "Coach Kal: tu coach de nutrición con IA — Fotocal",
               "desc": "Qué es Coach Kal, el asistente de IA de Fotocal: qué puede hacer, qué no, cuándo hablar con un profesional y qué datos usa. No es un médico."},
        "en": {"title": "Coach Kal: your AI nutrition coach — Fotocal",
               "desc": "What Coach Kal, the AI assistant in Fotocal, is: what it can do, what it cannot, when to see a professional and what data it uses. Not a doctor."}}

H1 = {"es": "Coach Kal: tu coach de nutrición con IA", "en": "Coach Kal: your AI nutrition coach"}
LEAD = {"es": "Lo que conviene saber antes de seguir un consejo de Coach Kal: qué es, qué no es, cuándo puede equivocarse y cuándo hablar con un profesional.",
        "en": "What to know before you follow a tip from Coach Kal: what it is, what it is not, when it can be wrong and when to talk to a professional."}

BODY = {
"es": """      <div class="answer-box"><ul class="coach-summary">
        <li><strong>Coach Kal es una inteligencia artificial, no una persona.</strong></li>
        <li>Da consejos generales; no sustituye a un médico ni a un dietista-nutricionista.</li>
        <li>Puede equivocarse: comprueba lo importante.</li>
      </ul></div>
      <h2 id="que-es">Qué es Coach Kal</h2>
      <p>Coach Kal es un asistente de inteligencia artificial dentro de la app Fotocal. Te da consejos generales de nutrición a partir de lo que registras: tus comidas, el agua, los pasos y el peso. Puedes preguntarle, por ejemplo, qué cenar con las calorías que te quedan o cómo llegar a tu proteína del día. Funciona en todos los planes, también en el gratis, sin límite de mensajes.</p>
      <h2 id="es-una-ia">Es una IA, no una persona</h2>
      <p>Las respuestas las escribe un modelo de inteligencia artificial, no una persona. Coach Kal <strong>no es un médico, ni un dietista-nutricionista, ni un psicólogo</strong>, y no diagnostica ni trata ninguna enfermedad. Sus consejos son información general, no un plan médico ni dietético hecho para ti.</p>
      <h2 id="puede-equivocarse">Puede equivocarse</h2>
      <p>Las respuestas de Coach Kal y las estimaciones de calorías pueden ser incorrectas o estar incompletas. Una foto no muestra todo el aceite de un plato, y un modelo de IA puede entender mal una pregunta. Comprueba la información importante y usa tu propio criterio antes de cambiar lo que comes.</p>
      <h2 id="profesional">Cuándo hablar con un profesional</h2>
      <p>En estos casos, habla con tu médico o con un dietista-nutricionista en lugar de seguir los consejos de una app:</p>
      <ul>
        <li>Si tienes una enfermedad, por ejemplo diabetes, una enfermedad del riñón o del corazón.</li>
        <li>Si estás embarazada o dando el pecho.</li>
        <li>Si tienes menos de 18 años.</li>
        <li>Si tienes o has tenido un trastorno de la conducta alimentaria, o una relación difícil con la comida.</li>
        <li>Si tomas medicación.</li>
        <li>Si sigues o quieres seguir una dieta muy baja en calorías.</li>
        <li>Si tu peso cambia de repente, sin que sepas por qué.</li>
      </ul>
      <div class="answer-box"><p><strong>En una emergencia, llama al 112 o al número de emergencias de tu país.</strong></p></div>
      <h2 id="tus-datos">Tus datos</h2>
      <p>Para responder, Coach Kal usa lo que registras en Fotocal: tus comidas, el agua, los pasos, el peso y tu objetivo. Tus mensajes se envían cifrados a nuestro proveedor de inteligencia artificial para generar la respuesta. Todo el detalle, incluido qué se guarda cuando valoras una respuesta, está en la <a href="../privacy-policy/">política de privacidad</a>.</p>
      <p><strong>No compartas en el chat datos personales sensibles</strong> que no hagan falta, como tu nombre completo, tu dirección, tu DNI, datos bancarios o información médica detallada.</p>
      <p>Las conversaciones con Coach Kal no se usan para mostrarte publicidad.</p>
      <h2 id="avisar">Cómo avisar de una respuesta incorrecta</h2>
      <ul>
        <li><strong>Desde la propia respuesta:</strong> bajo cada respuesta de Coach Kal, toca el botón «⋯» (Más) y luego «Informar de un problema». También puedes tocar el pulgar hacia abajo («No es útil») y decirnos qué falló.</li>
        <li><strong>Desde Ajustes:</strong> en «Ayuda y comentarios», toca «Enviar sugerencias».</li>
        <li><strong>Por correo:</strong> escribe a <a href="mailto:%(email)s">%(email)s</a>, o usa el <a href="../contact/">formulario de contacto</a>.</li>
      </ul>
      <p>Leemos cada aviso: nos ayuda a corregir lo que Coach Kal hace mal. Si quieres saber más sobre lo que puede hacer, está en <a href="../ai/">Coach Kal, el coach de IA de Fotocal</a>.</p>""",
"en": """      <div class="answer-box"><ul class="coach-summary">
        <li><strong>Coach Kal is an artificial intelligence, not a person.</strong></li>
        <li>It gives general tips; it does not replace a doctor or a registered dietitian.</li>
        <li>It can make mistakes: check what matters.</li>
      </ul></div>
      <h2 id="what-it-is">What Coach Kal is</h2>
      <p>Coach Kal is an artificial-intelligence assistant inside the Fotocal app. It gives general nutrition tips based on what you log: your meals, water, steps and weight. You can ask it, for example, what to have for dinner with the calories you have left, or how to reach your protein for the day. It works on every plan, the free one included, with no message limit.</p>
      <h2 id="it-is-an-ai">It is an AI, not a person</h2>
      <p>The answers are written by an artificial-intelligence model, not by a person. Coach Kal <strong>is not a doctor, a dietitian-nutritionist or a psychologist</strong>, and it does not diagnose or treat any condition. Its tips are general information, not a medical or dietary plan made for you.</p>
      <h2 id="it-can-be-wrong">It can make mistakes</h2>
      <p>Coach Kal's answers and calorie estimates can be wrong or incomplete. A photo does not show all the oil in a dish, and an AI model can misread a question. Check important information and use your own judgement before you change what you eat.</p>
      <h2 id="professional">When to talk to a professional instead</h2>
      <p>In these cases, talk to your doctor or a registered dietitian rather than following an app's tips:</p>
      <ul>
        <li>If you have a medical condition, for example diabetes, kidney disease or heart disease.</li>
        <li>If you are pregnant or breastfeeding.</li>
        <li>If you are under 18.</li>
        <li>If you have or have had an eating disorder, or a difficult relationship with food.</li>
        <li>If you take medication.</li>
        <li>If you follow, or want to follow, a very low-calorie diet.</li>
        <li>If your weight changes suddenly and you do not know why.</li>
      </ul>
      <div class="answer-box"><p><strong>In an emergency, call your local emergency number (112 in Europe, 911 in the US).</strong></p></div>
      <h2 id="your-data">Your data</h2>
      <p>To answer, Coach Kal uses what you log in Fotocal: your meals, water, steps, weight and goal. Your messages are sent encrypted to our artificial-intelligence provider to generate the answer. All the detail, including what is kept when you rate an answer, is in the <a href="../privacy-policy/">privacy policy</a>.</p>
      <p><strong>Do not share sensitive personal data in the chat</strong> that is not needed, such as your full name, address, ID number, bank details or detailed medical information.</p>
      <p>Your conversations with Coach Kal are not used to show you advertising.</p>
      <h2 id="report">How to report a wrong answer</h2>
      <ul>
        <li><strong>From the answer itself:</strong> under each Coach Kal answer, tap the «⋯» (More) button, then «Report a problem». You can also tap the thumbs-down («Not helpful») and tell us what went wrong.</li>
        <li><strong>From Settings:</strong> under «Help &amp; feedback», tap «Send suggestions».</li>
        <li><strong>By email:</strong> write to <a href="mailto:%(email)s">%(email)s</a>, or use the <a href="../contact/">contact form</a>.</li>
      </ul>
      <p>We read every report: it helps us fix what Coach Kal gets wrong. To learn more about what it can do, see <a href="../ai/">Coach Kal, Fotocal's AI coach</a>.</p>""",
}


def coach():
    check({l: {"title": META[l]["title"].replace(" — Fotocal", ""), "desc": META[l]["desc"]} for l in LANGS})
    blocks = []
    for l in LANGS:
        home, me = ("Inicio", "Coach Kal") if l == "es" else ("Home", "Coach Kal")
        url = SITE + ("coach-kal-ia/" if l == "es" else "en/coach-kal-ai/")
        ld = ld_block({"@context": "https://schema.org", "@type": "WebPage", "name": H1[l], "description": META[l]["desc"],
                       "inLanguage": l, "url": url, "dateModified": UPDATED, "publisher": GD.ORG}) + "\n" + crumbs_ld([(home, SITE + ("" if l == "es" else "en/")), (me, url)])
        blocks.append(article(l, H1[l], LEAD[l], BODY[l] % {"email": EMAIL}, UPDATED,
                              crumbs_html(l, [(home, "../"), (me, "./")]), ld, extra_class="coach-info"))
    write(PATH + "index.html", page(1, PATH, META, blocks, "coach-kal-ia"))


if __name__ == "__main__":
    coach()
    print("/coach-kal-ia/ written")
