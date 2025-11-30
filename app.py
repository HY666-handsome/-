# 移除eventlet依赖，使用默认异步模式
# import eventlet
# eventlet.monkey_patch()

from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit, join_room, leave_room
import emoji
import json
import os
import random
import re
from datetime import datetime
import re
import random
# 添加OpenAI导入
from openai import OpenAI

# AI大模型API配置
API_KEY = "sk-euietqptbobzpkilcvgzvgemfpkckgrzidcpsxheqfzrtbiu"
MODEL_NAME = "Qwen/Qwen2.5-7B-Instruct"
API_URL = "https://api.siliconflow.cn/v1"

# 初始化OpenAI客户端
client = OpenAI(
    api_key=API_KEY,
    base_url=API_URL
)

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'
socketio = SocketIO(app)  # 使用默认异步模式

# 存储用户会话管理
sessions = {}
# 在线用户列表
online_users = []
# 存储聊天记录
chat_history = []
MAX_HISTORY = 50
# 存储用户与川小农的对话历史，格式: {username: [{role: 'user/assistant', content: '消息内容'}, ...]}
user_conversation_history = {}
# 对话历史最大长度
MAX_CONVERSATION_HISTORY = 10
# 跟踪用户是否处于与川小农的对话模式中，格式: {username: True/False}
user_conversation_mode = {}

# 配置文件路径
CONFIG_FILE = 'config.json'

def load_config():
    """加载配置文件"""
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    else:
        # 默认配置
        default_config = {
            'servers': [
                {'name': '本地服务器', 'url': 'http://localhost:5000'}
            ]
        }
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(default_config, f, ensure_ascii=False, indent=4)
        return default_config

# 加载配置
config = load_config()

@app.route('/')
def index():
    """登录页面"""
    return render_template('login.html', servers=config['servers'])

@app.route('/chat')
def chat():
    """聊天室页面"""
    username = request.args.get('username')
    if not username or username in online_users:
        return render_template('login.html', servers=config['servers'], error='昵称已存在或无效')
    return render_template('chat.html', username=username, history=chat_history)

@app.route('/api/check_username', methods=['POST'])
def check_username():
    """检查用户名是否已存在"""
    data = request.json
    username = data.get('username')
    return jsonify({
        'available': username not in online_users
    })

@socketio.on('connect')
def handle_connect():
    """处理客户端连接"""
    print('客户端连接')
    # 等待join事件来处理用户加入逻辑

@socketio.on('disconnect')
def handle_disconnect():
    """处理客户端断开连接"""
    print('客户端断开连接')
    sid = request.sid
    username = None
    
    # 从sessions中查找断开连接的用户
    for user, session_sid in sessions.items():
        if session_sid == sid:
            username = user
            break
    
    if username:
        # 从会话和在线用户列表中移除
        del sessions[username]
        if username in online_users:
            online_users.remove(username)
        
        print(f'用户 {username} 已下线')
        
        # 离开聊天室
        leave_room('chat_room')
        
        # 广播用户下线消息
        system_message = {
            'type': 'system',
            'content': f'{username} 离开了聊天室',
            'time': datetime.now().strftime('%H:%M')
        }
        chat_history.append(system_message)
        if len(chat_history) > MAX_HISTORY:
            chat_history.pop(0)
        
        # 广播用户离开和更新用户列表
        emit('user_left', {
            'user': username,
            'users': online_users.copy()
        }, broadcast=True)
        emit('new_message', system_message, room='chat_room', broadcast=True)

@socketio.on('request_users')
def handle_request_users():
    """处理客户端请求在线用户列表"""
    emit('update_users', {'users': online_users.copy()})

@socketio.on('join')
def handle_join(data):
    """处理用户加入聊天室"""
    username = data['username']
    
    # 记录用户会话信息
    sessions[username] = request.sid
    online_users.append(username)
    
    # 加入聊天室
    join_room('chat_room')
    
    # 发送欢迎消息
    system_message = {
        'type': 'system',
        'content': f'{username} 加入了聊天室',
        'time': datetime.now().strftime('%H:%M')
    }
    chat_history.append(system_message)
    if len(chat_history) > MAX_HISTORY:
        chat_history.pop(0)
    
    print(f'用户 {username} 加入了聊天室')
    
    # 广播欢迎消息和用户列表更新
    emit('user_joined', {
        'user': username,
        'users': online_users.copy()
    }, broadcast=True)
    emit('new_message', system_message, room='chat_room', broadcast=True)
    
    # 发送历史消息给新用户
    emit('chat_history', chat_history)

@socketio.on('send_message')
def handle_message(data):
    """处理发送消息"""
    username = data.get('username')
    content = data.get('content', '').strip()
    
    if username and content:
        # 处理emoji
        content = emoji.emojize(content, language='alias')
        
        # 优先从前端获取message_type和mentioned_users
        message_type = data.get('message_type', 'normal')
        mentioned_users = data.get('mentioned_users', [])
        
        # 如果前端没有提供这些信息，则进行处理
        if not mentioned_users:
            # 处理@用户
            words = content.split()
            for word in words:
                if word.startswith('@') and len(word) > 1:
                    mentioned_user = word[1:]
                    if mentioned_user in online_users:
                        mentioned_users.append(mentioned_user)
                    # 识别@电影命令
                    elif mentioned_user == '电影':
                        message_type = 'command'
        
        # 使用正则表达式检查是否包含@川小农命令（增强匹配能力）
        is_chuannong_command = bool(re.search(r'@川小农(智能体)?', content))
        
        # 检查用户是否处于与川小农的持续对话模式
        in_conversation = user_conversation_mode.get(username, False)
        
        # 检查是否要结束对话
        if in_conversation and content == '结束':
            # 退出持续对话模式
            user_conversation_mode[username] = False
            is_end_command = True
            print(f"用户 {username} 结束了与川小农的对话")
        else:
            is_end_command = False
        
        if is_chuannong_command:
            message_type = 'command'
            print(f"检测到@川小农命令: {content} 来自用户: {username}")  # 添加调试日志
            # 设置用户为持续对话模式
            user_conversation_mode[username] = True
            print(f"用户 {username} 进入与川小农的持续对话模式")
        
        message = {
            'type': message_type,
            'username': username,
            'content': content,
            'time': datetime.now().strftime('%H:%M'),
            'mentioned_users': mentioned_users
        }
        
        chat_history.append(message)
        if len(chat_history) > MAX_HISTORY:
            chat_history.pop(0)
        
        # 先检查是否是@电影命令，不依赖于message_type条件顺序
        is_movie_command = False
        movie_url = None
        if '电影' in mentioned_users:
            # 改进URL提取正则表达式，支持更多格式，包括被反引号包围的URL
            url_pattern = r'(https?://[^\s`]+)'
            url_match = re.search(url_pattern, content)
            if url_match:
                movie_url = url_match.group(1)
                is_movie_command = True
                # 确保message_type正确设置为command
                message['type'] = 'command'
                print(f"检测到@电影命令，提取的URL: {movie_url}")
            else:
                # 调试信息，帮助理解URL提取失败的原因
                print(f"@电影命令检测到，但未找到URL，内容: {content}")
        
        # 先广播用户的原始消息（无论是否是命令）
        emit('new_message', message, broadcast=True)
        
        # 优先处理@电影命令
        if is_movie_command and movie_url:
            print(f"准备处理@电影命令，生成iframe嵌入")
            
            # 使用jx.m3u8.tv解析服务，无论什么类型的URL都进行解析
            # 构建解析URL
            iframe_src = f'https://jx.m3u8.tv/jiexi/?url={movie_url}'
            print(f"构建的解析URL: {iframe_src}")
            
            # 生成iframe HTML代码，增加更好的样式设置和兼容性属性
            iframe_html = f'<iframe src="{iframe_src}" width="480" height="270" frameborder="0" allowfullscreen sandbox="allow-scripts allow-same-origin allow-popups allow-forms" style="max-width: 100%; border-radius: 4px;"></iframe>'
            
            print(f"生成的iframe HTML: {iframe_html}")
            
            # 创建系统消息，包含iframe
            system_message = {
                'type': 'normal',
                'username': '系统',
                'content': f'{username} 分享了一个电影链接:<br>{iframe_html}',
                'time': datetime.now().strftime('%H:%M'),
                'mentioned_users': []
            }
            
            chat_history.append(system_message)
            if len(chat_history) > MAX_HISTORY:
                chat_history.pop(0)
            
            # 广播系统消息
            emit('new_message', system_message, broadcast=True)
            print(f"电影链接iframe已成功广播")
        # 处理川小农的响应情况
        # 1. 首次@川小农命令
        # 2. 用户处于持续对话模式（不是结束命令）
        elif (is_chuannong_command or (in_conversation and not is_end_command)):
            print(f"准备处理川小农响应，用户{username}处于{'持续对话模式' if in_conversation else '首次调用'}")
            
            # 调用川小农智能体处理函数
            # 如果是首次调用，保留@标记以便函数识别；如果是持续对话，直接传入内容
            if is_chuannong_command:
                response = handle_chuannong_command(username, content)
            else:
                # 持续对话模式下，需要将消息内容包装成@川小农的格式，保持函数处理一致性
                response = handle_chuannong_command(username, content)
                
            print(f"handle_chuannong_command返回结果: {response}")
            # 发送川小农的回复
            if response:
                print(f"准备发送川小农回复给所有用户")
                bot_message = {
                    'type': 'normal',
                    'username': '川小农',
                    'content': response,
                    'time': datetime.now().strftime('%H:%M'),
                    'mentioned_users': []
                }
                chat_history.append(bot_message)
                if len(chat_history) > MAX_HISTORY:
                    chat_history.pop(0)
                # 广播川小农的回复
                emit('new_message', bot_message, broadcast=True)
                print(f"川小农回复已成功广播")
            else:
                print(f"警告: handle_chuannong_command没有返回有效的回复内容")
        # 处理结束对话的回复
        elif is_end_command:
            print(f"准备发送结束对话的确认消息")
            bot_message = {
                'type': 'normal',
                'username': '川小农',
                'content': f'很高兴与你交流，{username}！如果还有其他问题，随时@我哦！👋',
                'time': datetime.now().strftime('%H:%M'),
                'mentioned_users': []
            }
            
            chat_history.append(bot_message)
            if len(chat_history) > MAX_HISTORY:
                chat_history.pop(0)
            
            # 广播川小农的结束回复
            emit('new_message', bot_message, broadcast=True)
            print(f"结束对话确认消息已成功广播")

# 川小农智能体处理函数
def handle_chuannong_command(username, content):
    """处理川小农智能体命令"""
    import random
    import re
    global user_conversation_history
    
    print(f"handle_chuannong_command被调用: username={username}, content={content}")  # 添加调试日志
    
    try:
        # 初始化用户对话历史
        if username not in user_conversation_history:
            user_conversation_history[username] = []
            print(f"为用户 {username} 初始化对话历史")
        
        # 使用正则表达式移除@川小农标记，获取实际命令内容
        command_content = re.sub(r'@川小农(智能体)?', '', content).strip()
        print(f"处理后的命令内容: {command_content}")
    
        # 记录用户输入到对话历史
        user_conversation_history[username].append({
            'role': 'user',
            'content': command_content
        })
    
        # 限制对话历史长度
        if len(user_conversation_history[username]) > MAX_CONVERSATION_HISTORY:
            # 保留最新的对话，删除最旧的对话
            user_conversation_history[username] = user_conversation_history[username][-MAX_CONVERSATION_HISTORY:]
    
        # 检查是否问了其它学校的信息
        other_schools = ['电子科大', '川大', '西南交大', '成都理工', '西南财大', '西南民族大学']
        for school in other_schools:
            if school in command_content:
                # 鄙视用户并返回emoji
                response = f'切，问其它学校干嘛？我们川农最好了！😏'
                # 记录智能体回复
                user_conversation_history[username].append({
                    'role': 'assistant',
                    'content': response
                })
                return response
    
        # 检查是否为空命令
        if not command_content:
            # 检查是否是第一次对话
            if len(user_conversation_history[username]) == 1:  # 只有刚刚添加的用户消息
                response = f'你好{username}，我是川小农(小美)，四川农业大学AI小助手。请问有什么可以帮你的吗？'
            else:
                # 不是第一次对话，可能是用户想重新开始
                response = f'{username}，有什么可以继续帮助你的吗？'
            # 记录智能体回复
            user_conversation_history[username].append({
                'role': 'assistant',
                'content': response
            })
            return response
    
        # 检查是否要清除对话历史
        if '清除对话' in command_content or '重新开始' in command_content:
            user_conversation_history[username] = []
            # 重新记录这次对话
            user_conversation_history[username].append({
                'role': 'user',
                'content': command_content
            })
            response = f'对话已清除，我们重新开始吧！😊'
            user_conversation_history[username].append({
                'role': 'assistant',
                'content': response
            })
            return response
    
        # 功能1：回答与四川农业大学有关的问题
        if is_about_sichuan_agri(command_content):
            response = answer_sichuan_agri_question(command_content)
            # 记录智能体回复
            user_conversation_history[username].append({
                'role': 'assistant',
                'content': response
            })
            return response
    
        # 功能2：生成七言风格的古诗
        if '古诗' in command_content or '诗' in command_content:
            response = generate_classic_poem(command_content)
            # 记录智能体回复
            user_conversation_history[username].append({
                'role': 'assistant',
                'content': response
            })
            return response
    
        # 功能3：生成学校通知
        if '通知' in command_content:
            response = generate_school_notice(command_content)
            # 记录智能体回复
            user_conversation_history[username].append({
                'role': 'assistant',
                'content': response
            })
            return response
        
        # 调用AI大模型获取回复
        try:
            print(f"准备调用AI大模型API获取回复")
            
            # 构建system prompt，设置角色定位
            system_prompt = "你是川小农，四川农业大学的AI小助手。你的任务是友好地回答用户的问题，特别是关于四川农业大学的问题。请使用简洁明了的语言，语气要亲切活泼。"
            
            # 准备消息列表
            messages = [
                {"role": "system", "content": system_prompt}
            ]
            
            # 添加历史对话（如果有）
            for msg in user_conversation_history[username]:
                messages.append(msg)
            
            # 调用OpenAI API
            completion = client.chat.completions.create(
                model=MODEL_NAME,
                messages=messages,
                max_tokens=1000,
                temperature=0.7,
                top_p=0.9,
                frequency_penalty=0,
                presence_penalty=0
            )
            
            # 获取AI回复
            response = completion.choices[0].message.content.strip()
            print(f"AI大模型返回的回复: {response}")
            
        except Exception as api_error:
            print(f"调用AI大模型API时发生错误: {str(api_error)}")
            # 处理API错误，使用备用回复
            response = f"抱歉{username}，我的思考系统暂时有点问题。请稍后再试吧！"
    
        # 记录智能体回复
        user_conversation_history[username].append({
            'role': 'assistant',
            'content': response
        })
        print(f"返回给用户 {username} 的回复: {response}")
        return response
    
    except Exception as e:
        # 捕获所有异常，确保函数总是返回一个响应
        print(f"处理@川小农命令时发生错误: {str(e)}")
        error_response = f"抱歉，我在处理您的请求时遇到了一些问题。请稍后再试。"
        # 即使出错，也要记录到对话历史
        if username in user_conversation_history:
            user_conversation_history[username].append({
                'role': 'assistant',
                'content': error_response
            })
        return error_response

def is_follow_up_question(username, current_question):
    """判断是否是跟进问题"""
    if username not in user_conversation_history:
        return False
    
    conversation = user_conversation_history[username]
    
    # 如果对话历史少于2条，不可能是跟进问题
    if len(conversation) < 2:
        return False
    
    # 检查是否包含跟进关键词
    follow_up_keywords = ['那', '那么', '然后', '还有', '再问', '继续', '此外', '另外', '吗', '呢']
    for keyword in follow_up_keywords:
        if keyword in current_question:
            return True
    
    # 检查是否是简短问题，可能是对之前回答的追问
    if len(current_question) < 10 and ('?' in current_question or '？' in current_question):
        return True
    
    return False

def handle_follow_up_question(username, question):
    """处理跟进问题"""
    conversation = user_conversation_history[username]
    
    # 获取最近的几条对话
    recent_conversations = conversation[-5:]  # 只看最近的5条消息
    
    # 分析最近的智能体回复，生成相关的跟进回复
    last_assistant_reply = None
    for msg in reversed(recent_conversations):
        if msg['role'] == 'assistant':
            last_assistant_reply = msg['content']
            break
    
    if not last_assistant_reply:
        return '我不太明白你的意思，可以说得更清楚一些吗？'
    
    # 基于最近的智能体回复生成跟进回答
    # 这里可以根据需要扩展更复杂的逻辑
    if '校区' in last_assistant_reply:
        if '成都' in question or '哪个' in question or '哪个校区' in question:
            return '成都校区是川农最大的校区，位于成都市温江区惠民路211号，主要有农学院、动物科技学院等学院。'
        elif '雅安' in question:
            return '雅安校区是川农的老校区，位于雅安市雨城区新康路46号，环境优美，适合学习和生活。'
        elif '都江堰' in question:
            return '都江堰校区位于成都市都江堰市建设路288号，主要有建筑与城乡规划学院、土木工程学院等。'
    
    if '校长' in last_assistant_reply:
        return '吴德校长是一位非常优秀的教育工作者，致力于学校的发展和人才培养。'
    
    if '历史' in last_assistant_reply:
        return '川农有着悠久的办学历史，培养了无数优秀人才，为国家的农业发展做出了重要贡献。'
    
    # 通用跟进回复
    follow_up_responses = [
        '关于这个问题，我还可以提供更多信息，你想了解哪方面呢？',
        '如果你对刚才的话题感兴趣，可以继续问我更多细节。',
        '这个问题比较复杂，我需要更多信息才能给出准确回答。',
        '你是想了解更多相关信息，还是有其他方面的问题？'
    ]
    
    return random.choice(follow_up_responses)

def is_about_sichuan_agri(content):
    """检查内容是否与四川农业大学相关"""
    keywords = ['川农', '四川农大', '四川农业大学', '成都校区', '雅安校区', '都江堰校区', '校长', '历史', '专业', '分数线', '排名']
    for keyword in keywords:
        if keyword in content:
            return True
    return False

def answer_sichuan_agri_question(question):
    """回答四川农业大学相关问题"""
    # 预定义一些常见问题和答案
    qa_pairs = {
        '川农有几个校区': '四川农业大学有三个校区：成都校区、雅安校区和都江堰校区。',
        '川农校长是谁': '四川农业大学现任校长是吴德。',
        '川农历史': '四川农业大学始建于1906年，前身是四川通省农业学堂，是我国最早的农业高等院校之一。',
        '川农优势专业': '川农的优势专业包括动物医学、作物学、畜牧学、林学、农业资源与环境等。',
        '川农排名': '四川农业大学是国家"双一流"建设高校，在全国农林类高校中排名前列。',
        '川农分数线': '川农的录取分数线因年份、省份和专业不同而有所差异，建议关注学校官方网站获取最新信息。'
    }
    
    # 匹配预定义问题
    for key, answer in qa_pairs.items():
        if key in question:
            return answer
    
    # 通用回答
    return '四川农业大学是一所有着悠久历史和优秀传统的农林类高校，欢迎你报考我们学校！'

def generate_classic_poem(content):
    """生成七言风格的古诗"""
    # 随机生成一些与内容相关或通用的七言诗句
    poems = [
        '川农校园春意浓，莘莘学子志向鸿。\n书山有路勤为径，学海无涯苦作舟。',
        '锦城四月好风光，川农园内百花香。\n青春岁月莫虚度，奋斗人生最辉煌。',
        '雅安多山雾气蒙，求学问道在川农。\n艰辛求索终有获，功成必定在其中。',
        '都江堰水润天府，川农学子多奇志。\n寒窗苦读十余载，金榜题名正当时。',
        '农林学府育英才，川农精神代代传。\n振兴乡村担使命，科技兴农谱新篇。'
    ]
    
    # 根据关键词选择更匹配的诗句
    if '春天' in content or '春' in content:
        return poems[0]
    elif '校园' in content or '学校' in content:
        return poems[1]
    elif '雅安' in content:
        return poems[2]
    elif '都江堰' in content:
        return poems[3]
    else:
        # 随机选择一首
        return random.choice(poems)

def generate_school_notice(content):
    """生成学校通知"""
    # 提取通知主题
    title_match = re.search(r'关于(.+?)的通知', content)
    if title_match:
        title = title_match.group(1)
    else:
        title = '重要事项'
    
    # 生成通知内容
    notice_content = '通知主要内容需要根据具体情况填写。'
    
    # 根据关键词定制通知内容
    if '会议' in content:
        notice_content = '为了更好地推进相关工作，现定于下周一上午9点在学术报告厅召开全体教职工会议，请准时参加。'
    elif '考试' in content:
        notice_content = '期末考试将于下周一开始，请同学们做好准备，遵守考试纪律，诚信应考。'
    elif '放假' in content:
        notice_content = '根据学校安排，本学期将于7月15日开始放假，下学期于9月1日开学，请同学们注意假期安全。'
    
    # 构建完整通知格式
    notice = f"关于{title}的通知\n\n全校师生：\n    {notice_content}\n\n    特此通知。\n    四川农业大学\n    {datetime.now().strftime('%Y年%m月%d日')}"
    
    return notice

if __name__ == '__main__':
    # 获取本机IP地址
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        local_ip = s.getsockname()[0]
        s.close()
    except:
        local_ip = 'localhost'
    
    print(f'服务器启动在: http://{local_ip}:5000')
    print(f'也可访问: http://localhost:5000')
    
    # 启动服务器
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)