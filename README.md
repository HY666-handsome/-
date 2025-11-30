# 聊天室应用

一个功能丰富的实时聊天室应用，支持AI对话、视频分享、历史记录等功能。

## 功能特性

### 1. 基础聊天功能
- 实时消息发送和接收
- 用户在线状态显示
- 消息历史记录保存（最多50条）
- 用户名重复检测

### 2. 特殊功能
#### @川小农 AI助手
- 通过`@川小农`命令与AI助手对话
- 支持连续对话模式（输入"结束"退出）
- 特殊的消息样式和动画效果
- 代码块格式化显示

#### @电影 视频分享
- 通过`@电影 URL`命令分享视频链接
- 使用jx.m3u8.tv解析服务支持多种视频源
- 直接在聊天界面中播放视频

### 3. 用户体验增强
- 本地消息历史存储（最多100条）
- 一键清除本地历史记录功能
- 消息气泡样式优化
- 响应式设计，适配不同屏幕尺寸

## 技术栈

- **后端**：Python + Flask + Socket.IO
- **前端**：HTML5 + CSS3 + JavaScript
- **AI集成**：OpenAI API
- **数据存储**：内存存储（服务器端）+ localStorage（客户端）

## 安装部署

### 环境要求
- Python 3.6+
- pip包管理工具

### 安装步骤

1. **克隆项目**
```bash
git clone <项目地址>
cd 实训自建聊天室
```

2. **创建虚拟环境**
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

3. **安装依赖包**
```bash
pip install flask flask-socketio emoji openai
```

4. **配置AI服务（可选）**
修改`app.py`中的AI配置信息：
```python
API_KEY = "sk-your-api-key"
MODEL_NAME = "Qwen/Qwen2.5-7B-Instruct"
API_URL = "https://api.siliconflow.cn/v1"
```

5. **启动服务器**
```bash
python app.py
```

6. **访问应用**
打开浏览器，访问：
- http://localhost:5000
- 或 http://[本机IP]:5000

## 使用说明

### 基本使用
1. 输入用户名登录聊天室
2. 在底部输入框输入消息，按回车发送
3. 左侧边栏显示当前在线用户列表

### @川小农 AI助手
- 发送`@川小农 问题`获取AI回答
- 之后直接输入问题可继续对话
- 输入`结束`退出连续对话模式

### @电影 视频分享
- 发送`@电影 视频URL`分享视频
- 系统会自动解析URL并在聊天框中显示播放器
- 支持各大视频网站链接

### 本地历史记录
- 聊天记录会自动保存到本地浏览器存储
- 刷新页面后可恢复历史消息
- 点击输入框旁边的清除按钮可删除本地历史

## 项目结构

```
实训自建聊天室/
├── app.py              # 后端主程序
├── config.json         # 配置文件
├── templates/          # HTML模板
│   ├── chat.html       # 聊天室页面
│   └── login.html      # 登录页面
├── venv/               # Python虚拟环境
└── README.md           # 项目说明文档
```

## 开发说明

### 后端扩展
- 修改`app.py`中的`handle_chuannong_command`函数可扩展AI功能
- 更新`handle_message`函数可添加新的命令处理

### 前端扩展
- 聊天界面样式位于`chat.html`中的`<style>`标签内
- 消息处理逻辑在`addMessageToChat`函数中
- 本地存储相关功能在`saveMessageToLocalStorage`和`loadMessagesFromLocalStorage`函数中

## 注意事项

1. 服务器重启后，内存中的聊天历史会丢失
2. 本地历史记录仅保存在当前浏览器中
3. AI功能需要有效的API密钥才能使用
4. 视频解析服务依赖于第三方网站，可能会受到限制

## License

MIT License

## 贡献指南

欢迎提交Issue和Pull Request来改进这个项目！