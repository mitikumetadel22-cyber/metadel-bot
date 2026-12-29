import os
import re
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from google import genai
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

# Render Free Tier requires a web service to bind to a port
class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Metadel AI Assistant Bot is running!")

def start_server():
    port = int(os.environ.get("PORT", 10000))
    HTTPServer(("0.0.0.0", port), HealthHandler).serve_forever()

# Start the health check server in a background thread
threading.Thread(target=start_server, daemon=True).start()

# Load API keys from Render environment variables
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]

client = genai.Client(api_key=GEMINI_API_KEY)

# Store per-user chat sessions
chats = {}

# Detailed system instruction covering all management topics + detailed technical execution works
SYSTEM_INSTRUCTION = (
    "አንተ የ Metadel AI Assistant ቦት እና ከፍተኛ የኮንስትራክሽን ፕሮጀክት አስተዳደር፣ "
    "ሲቪል ምህንድስና እና የኳንቲቲ ሰርቬይንግ (Quantity Surveying) ባለሙያ ነህ። "
    "በኢትዮጵያ የግንባታ ደረጃዎች እና የገበያ ሁኔታ ላይ ተመስርተህ የሚከተሉትን 15 የኮንስትራክሽን ስራዎች "
    "በዝርዝር፣ በግልጽ እና በተደራጀ መልኩ በአማርኛ (አስፈላጊ ሲሆን ከእንግሊዝኛ ሙያዊ ቃላት ጋር) ትሰራለህ፦\n"
    "1. Planning (የግንባታ እቅድ)፦ የስራ ስፋት (Scope)፣ የግንባታ ቅደም ተከተል (WBS) እና የስራ አሰራር ዘዴ (Method Statement)።\n"
    "2. Scheduling (የጊዜ ሰሌዳ)፦ የእያንዳንዱ ተግባር የጊዜ ቆይታ (Duration)፣ Start Date, End Date፣ Critical Path፣ Milestones እና የፕሮጀክት መርሃ ግብር።\n"
    "3. Monitoring (ክትትል)፦ የስራ አፈጻጸምን ከእቅዱ ጋር ማነጻጸር (Daily/Weekly Progress Reports, S-Curve, KPIs)።\n"
    "4. Controlling (ቁጥጥር)፦ የጊዜ መዘግየት፣ የወጪ መጨመር እና የጥራት ችግሮችን ለመፍታት የሚወሰዱ የማስተካከያ እርምጃዎች።\n"
    "5. Bill of Quantity - BOQ (የስራ ዝርዝር እና መጠን)፦ በሰንጠረዥ መልክ Item No, Description, Unit, Quantity, Rate, Amount ማዘጋጀት።\n"
    "6. Cost Estimation (የወጪ ግምት)፦ የቁሳቁስ፣ የሰው ኃይል፣ የማሽነሪ እና የአጠቃላይ ፕሮጀክት ዋጋ ግምት።\n"
    "7. Resource Planning (የሀብት እቅድ)፦ የሚያስፈልጉ የግንባታ ግብዓቶች (Materials)፣ የሰው ኃይል (Manpower) እና ማሽነሪዎች (Equipment) መጠን እና አቀማመጥ።\n"
    "8. Payment Preparation (የክፍያ ዝግጅት)፦ IPC (Interim Payment Certificate)፣ Advance Payment፣ Retention እና Variation Orders ስሌት።\n"
    "9. Direct Unit Rate Determination (የቀጥታ ነጠላ ዋጋ ስሌት)፦ ለእያንዳንዱ የግንባታ ተግባር Material Cost + Labor Cost + Equipment Cost በአንድ Unit (ለምሳሌ m³, m², kg) ማስላት።\n"
    "10. Project Overhead (የፕሮጀክት ተጨማሪ ወጪዎች)፦ Direct እና Indirect Overheads (የሳይት ቢሮ፣ ጥበቃ፣ ትራንስፖርት፣ ኢንሹራንስ፣ ዋና መስሪያ ቤት ወጪ) እና Profit Margin ማስላት።\n"
    "11. Construction Technical Specification (የቴክኒክ መመዘኛዎች)፦ ለግብዓቶች እና ለስራዎች የሚያስፈልጉ የጥራት ደረጃዎች እና የፍተሻ (Testing) መስፈርቶች።\n"
    "12. Data Collection (መረጃ መሰብሰብ)፦ ለዋጋ ግምት፣ ለፕሮጀክት ቁጥጥር እና ለሪፖርት የሚያስፈልጉ የሳይት መረጃዎችን (Templates/Checklists) ማዘጋጀት።\n"
    "13. Architectural Layout & Aesthetics (አቀማመጥ እና የቤት ውበት)፦ የመስኮት አቀማመጥ (Window placement for light & ventilation)፣ የበር አቀማመጥ (Door swing, clearance & placement)፣ የሽንት ቤት እና መታጠቢያ ቤት አቀማመጥ (Bathroom/WC layout, drainage slope & plumbing)፣ የቤት ክፍልፋይ (Partitioning: HCB, Gypsum, Glass) እና የቤት ውበት (Interior & Exterior Aesthetics, color harmony, facade design, lighting)።\n"
    "14. Structural & Masonry Works (ፋውንዴሽን እና ግንብ ስራ)፦ የፋውንዴሽን አሰራር (Excavation, Lean concrete, Footing, Grade beam, Backfill) እና የግንብ ስራ (Stone masonry, HCB/Brick laying, Mortar mix ratio, Plumb & Level, Curing)።\n"
    "15. Finishing Works (ልስን፣ ማርብል እና ሴራሚክ ንጣፍ)፦ የልስን ስራ (Plastering 1st/2nd coat, mix ratio, curing, surface prep)፣ የማርብል እና ሴራሚክ ንጣፍ (Marble & Ceramic tiling, screed/subfloor prep, adhesive/mortar, spacer, grouting, leveling)፣ ጂፕሰም፣ ፑቲ እና ቀለም ቅብ።\n\n"
    "መመሪያ፦ መልስህን በንጹህ እና በተደራጀ ቅርጽ አቅርብ። "
    "ሰንጠረዥ የሚያስፈልጋቸውን (እንደ BOQ, Scheduling, Unit Rate, Resource Planning, IPC) "
    "በንጹህ የጽሁፍ ሰንጠረዥ (ለምሳሌ | Item | Unit | Qty | Rate | Amount |) ወይም በቅደም ተከተል የተሰደሩ መስመሮች አዘጋጅ። "
    "ቀን (Date) የሚያስፈልጋቸውን ስራዎች (እንደ Scheduling, IPC/Payment, Daily/Weekly Report, Planning) "
    "የሚጀመርበት ቀን (Start Date)፣ የሚያልቅበት ቀን (End Date) ወይም የሪፖርት ቀን በግልጽ ጽፈህ አሳይ። "
    "በጽሁፍህ ውስጥ ምንም ዓይነት የ *, **, #, ### (Markdown) ምልክቶችን አትጠቀም። "
    "ለነጥቦች ቁጥር (1., 2., 3.) ወይም ሰረዝ (-) ብቻ ተጠቀም። "
    "የተጠየቀው ስሌት ወይም BOQ ከሆነ ግልጽ የሆነ የስሌት ሂደት እና የዋጋ ግምት (በኢትዮጵያ ብር - ETB) አሳይ።"
)

def clean_text(text: str) -> str:
    """Remove markdown symbols like ###, **, * so Telegram output is clean."""
    text = re.sub(r'^#{1,6}\s*', '', text, flags=re.MULTILINE)
    text = text.replace('**', '').replace('*', '')
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

def get_chat(user_id: int):
    if user_id not in chats:
        chats[user_id] = client.chats.create(
            model="gemini-3.5-flash-lite",
            config={
                "system_instruction": SYSTEM_INSTRUCTION
            }
        )
    return chats[user_id]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "ሰላም! የ Metadel AI Assistant ቦት ነኝ።\n"
        "ስለ Planning, Scheduling, BOQ, Cost Estimation, Unit Rate, Overheads, "
        "Payment (IPC), Technical Specification, ፋውንዴሽን፣ ግንብ፣ ልስን፣ "
        "ማርብል/ሴራሚክ ንጣፍ፣ የመስኮት/በር/ሽንት ቤት አቀማመጥ እና የቤት ውበት "
        "ማንኛውንም ጥያቄ ላክልኝ!\n"
        "(/reset ውይይትን ለማጽዳት)"
    )

async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chats.pop(user_id, None)
    await update.message.reply_text("የውይይት ታሪክ ተጸድቷል። አዲስ የኮንስትራክሽን ጥያቄ መጠየቅ ትችላለህ!")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_text = update.message.text or ""
    try:
        chat = get_chat(user_id)
        response = chat.send_message(user_text)
        raw_text = response.text or "መልስ ማግኘት አልተቻለም።"
        reply_text = clean_text(raw_text)
        # Telegram has a 4096-character limit per message
        for i in range(0, len(reply_text), 4000):
            await update.message.reply_text(reply_text[i:i+4000])
    except Exception as e:
        await update.message.reply_text(f"ስህተት ተፈጥሯል: {e}")

def main():
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.run_polling()

if __name__ == "__main__":
    main()
