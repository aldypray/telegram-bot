import os
import logging
import requests
from flask import Flask
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes

# Setup logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Environment variables
TELEGRAM_TOKEN = os.getenv('TELEGRAM_TOKEN')
DEEPSEEK_API_KEY = os.getenv('DEEPSEEK_API_KEY')

@app.route('/')
def home():
    return "🤖 Telegram + DeepSeek Bot is Running!"

@app.route('/health')
def health():
    return "OK"

def query_deepseek(prompt):
    """Query DeepSeek API"""
    if not DEEPSEEK_API_KEY:
        return "❌ DeepSeek API key not configured"
    
    url = "https://api.deepseek.com/v1/chat/completions"
    
    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json"
    }
    
    data = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "max_tokens": 1000,
        "temperature": 0.7,
        "stream": False
    }
    
    try:
        response = requests.post(url, json=data, headers=headers, timeout=30)
        response.raise_for_status()
        
        result = response.json()
        return result["choices"][0]["message"]["content"]
        
    except requests.exceptions.Timeout:
        return "⏰ Request timeout - coba lagi ya"
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 429:
            return "⚠️ Rate limit exceeded - coba beberapa saat lagi"
        elif e.response.status_code == 401:
            return "❌ API key invalid - check your DeepSeek API key"
        else:
            return f"❌ HTTP error: {e.response.status_code}"
    except Exception as e:
        return f"❌ Error: {str(e)}"

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle incoming messages"""
    try:
        user_message = update.message.text
        user_id = update.message.from_user.id
        
        logger.info(f"Message from {user_id}: {user_message}")
        
        # Show typing action
        await update.message.chat.send_action(action="typing")
        
        # Get response from DeepSeek
        bot_response = query_deepseek(user_message)
        
        # Split long messages (Telegram limit: 4096 chars)
        if len(bot_response) > 4000:
            chunks = [bot_response[i:i+4000] for i in range(0, len(bot_response), 4000)]
            for chunk in chunks:
                await update.message.reply_text(chunk)
        else:
            await update.message.reply_text(bot_response)
            
    except Exception as e:
        logger.error(f"Error in handle_message: {e}")
        await update.message.reply_text("❌ Maaf, terjadi error. Coba lagi nanti.")

def run_bot():
    """Run Telegram bot"""
    if not TELEGRAM_TOKEN:
        logger.error("❌ TELEGRAM_TOKEN not found!")
        return
    
    try:
        application = Application.builder().token(TELEGRAM_TOKEN).build()
        
        # Add message handler
        application.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message)
        )
        
        logger.info("🤖 Bot started polling...")
        application.run_polling(
            drop_pending_updates=True,
            allowed_updates=["message", "callback_query"]
        )
        
    except Exception as e:
        logger.error(f"❌ Bot error: {e}")

if __name__ == '__main__':
    import threading
    
    # Run bot in separate thread
    bot_thread = threading.Thread(target=run_bot, daemon=True)
    bot_thread.start()
    
    # Run Flask app
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)