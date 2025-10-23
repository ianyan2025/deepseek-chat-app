from flask import Flask, render_template, request, jsonify
import requests
import json
import os
from datetime import datetime

app = Flask(__name__)

# DeepSeek API配置
API_KEY = "sk-d6925c8da0d14452ad59c8ea59f03291"  # 替换为你的真实API密钥
API_URL = "https://api.deepseek.com/chat/completions"

headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {API_KEY}"
}

# 文件路径配置
HISTORY_FILE = "chat_history.json"
SETTINGS_FILE = "user_settings.json"

def load_chat_history():
    """加载对话历史"""
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_chat_history(history):
    """保存对话历史"""
    try:
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"保存历史失败: {e}")

def load_user_settings():
    """加载用户设置"""
    default_settings = {
        "temperature": 0.7,
        "max_tokens": 2000,
        "system_prompt": "你是一个有帮助的AI助手，回答要友好且详细",
        "theme": "default",
        "auto_save": True,
        "stream_response": False
    }
    
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                user_settings = json.load(f)
                # 合并默认设置和用户设置
                default_settings.update(user_settings)
        except:
            pass
    
    return default_settings

def save_user_settings(settings):
    """保存用户设置"""
    try:
        with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"保存设置失败: {e}")

# 加载数据
conversations = load_chat_history()
user_settings = load_user_settings()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.json
        user_message = data.get('message')
        conversation_id = data.get('conversation_id', 'default')
        
        # 获取或初始化对话历史
        if conversation_id not in conversations:
            conversations[conversation_id] = {
                "title": user_message[:20] + "..." if len(user_message) > 20 else user_message,
                "messages": [
                    {"role": "system", "content": user_settings["system_prompt"]}
                ],
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        
        # 添加用户消息到历史
        conversations[conversation_id]["messages"].append({
            "role": "user", 
            "content": user_message,
            "timestamp": datetime.now().strftime("%H:%M:%S")
        })
        
        # 更新对话更新时间
        conversations[conversation_id]["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # 使用用户设置准备API请求
        api_data = {
            "model": "deepseek-chat",
            "messages": conversations[conversation_id]["messages"],
            "temperature": user_settings["temperature"],
            "max_tokens": user_settings["max_tokens"]
        }
        
        # 调用DeepSeek API
        response = requests.post(API_URL, headers=headers, json=api_data, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            ai_reply = result["choices"][0]["message"]["content"]
            
            # 添加AI回复到历史
            conversations[conversation_id]["messages"].append({
                "role": "assistant", 
                "content": ai_reply,
                "timestamp": datetime.now().strftime("%H:%M:%S")
            })
            
            # 自动保存
            if user_settings["auto_save"]:
                save_chat_history(conversations)
            
            return jsonify({
                "success": True,
                "reply": ai_reply,
                "conversation_id": conversation_id
            })
        else:
            # 移除失败的用户消息
            conversations[conversation_id]["messages"].pop()
            return jsonify({
                "success": False,
                "error": f"API请求失败: {response.status_code}"
            })
    
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"服务器错误: {str(e)}"
        })

@app.route('/new_chat', methods=['POST'])
def new_chat():
    conversation_id = f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    return jsonify({
        "success": True, 
        "conversation_id": conversation_id,
        "message": "新对话已创建"
    })

@app.route('/history', methods=['GET'])
def get_history():
    """获取对话历史列表"""
    history_list = []
    for conv_id, conv_data in conversations.items():
        history_list.append({
            "id": conv_id,
            "title": conv_data["title"],
            "created_at": conv_data["created_at"],
            "updated_at": conv_data["updated_at"],
            "message_count": len([msg for msg in conv_data["messages"] if msg["role"] != "system"])
        })
    
    # 按更新时间倒序排列
    history_list.sort(key=lambda x: x["updated_at"], reverse=True)
    return jsonify(history_list)

@app.route('/settings', methods=['GET', 'POST'])
def handle_settings():
    """获取或更新用户设置"""
    global user_settings
    
    if request.method == 'GET':
        return jsonify({"success": True, "settings": user_settings})
    
    elif request.method == 'POST':
        try:
            new_settings = request.json
            # 更新用户设置
            user_settings.update(new_settings)
            save_user_settings(user_settings)
            
            return jsonify({"success": True, "settings": user_settings})
        except Exception as e:
            return jsonify({"success": False, "error": str(e)})

@app.route('/export/<conversation_id>', methods=['GET'])
def export_conversation(conversation_id):
    """导出对话为文本文件"""
    if conversation_id in conversations:
        conv_data = conversations[conversation_id]
        export_content = f"对话标题: {conv_data['title']}\n"
        export_content += f"创建时间: {conv_data['created_at']}\n"
        export_content += f"最后更新: {conv_data['updated_at']}\n"
        export_content += "=" * 50 + "\n\n"
        
        for msg in conv_data["messages"]:
            if msg["role"] != "system":
                role = "用户" if msg["role"] == "user" else "AI助手"
                export_content += f"{role} ({msg.get('timestamp', '')}):\n"
                export_content += f"{msg['content']}\n\n"
        
        return jsonify({
            "success": True,
            "filename": f"{conversation_id}.txt",
            "content": export_content
        })
    else:
        return jsonify({"success": False, "error": "对话不存在"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)