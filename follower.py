import whisper
import pyaudio
import numpy as np
import time
import requests
import re
from lerobot.robots.so101_follower import SO101Follower
from lerobot.robots.so101_follower.config_so101_follower import SO101FollowerConfig

# ==========================================
# 1. 初始化配置
# ==========================================
print("⏳ 正在加载 Whisper 模型...")
# 请确保路径正确
whisper_model = whisper.load_model("small", download_root="D:\\Models\\whisper")
print("✅ Whisper 模型加载完成")

# Ollama服务器地址
OLLAMA_API_URL = "http://localhost:11434/api/generate"

# 机械臂配置
ROBOT_PORT = "COM7"
ROBOT_ID = "so101_follower"

# ==========================================
# 2. 关节位置参数 (已修复手腕乱转问题 wrist_roll=0.0)
# ==========================================
LEFT_POSITIONS = {
    "shoulder_pan.pos": -99.27, 
    "shoulder_lift.pos": -99.10,
    "elbow_flex.pos": 95.52, 
    "wrist_flex.pos": 72.03,
    "wrist_roll.pos": 0.0,
    "gripper.pos": 0.60
}

RIGHT_POSITIONS = {
    "shoulder_pan.pos": 98.98, 
    "shoulder_lift.pos": -99.10,
    "elbow_flex.pos": 95.52, 
    "wrist_flex.pos": 71.94,
    "wrist_roll.pos": 0.0,
    "gripper.pos": 0.60
}

MIDDLE_POSITIONS = {
    "shoulder_pan.pos": -4.46, 
    "shoulder_lift.pos": -99.10,
    "elbow_flex.pos": 95.52, 
    "wrist_flex.pos": 71.94,
    "wrist_roll.pos": 0.0,
    "gripper.pos": 0.60
}

# ==========================================
# 3. 核心功能函数
# ==========================================

def record_audio_fixed(duration=1.5, rate=16000, channels=1):
    """
    固定时长录制音频
    duration: 录制时长（秒）
    """
    p = pyaudio.PyAudio()
    
    frames_per_buffer = 1024
    total_frames = int(rate / frames_per_buffer * duration)
    
    stream = p.open(
        format=pyaudio.paInt16,
        channels=channels,
        rate=rate,
        input=True,
        frames_per_buffer=frames_per_buffer
    )

    print(f"🎤 开始录制 {duration} 秒音频...", end=" ")
    frames = []

    try:
        for i in range(total_frames):
            data = stream.read(frames_per_buffer, exception_on_overflow=False)
            frames.append(data)
            if i % 5 == 0: # 进度点
                print(".", end='', flush=True)
    finally:
        print(" 🛑")
        stream.stop_stream()
        stream.close()
        p.terminate()

    audio_data = np.frombuffer(b''.join(frames), dtype=np.int16)
    return audio_data.astype(np.float32) / 32768.0


def control_robot(action_type):
    """控制机械臂移动"""
    try:
        config = SO101FollowerConfig(port=ROBOT_PORT, id=ROBOT_ID)
        robot = SO101Follower(config)

        print(f"🔗 连接机械臂 ({ROBOT_PORT})...")
        robot.connect()

        if action_type == "左转":
            target_positions = LEFT_POSITIONS
        elif action_type == "右转":
            target_positions = RIGHT_POSITIONS
        elif action_type == "中间":
            target_positions = MIDDLE_POSITIONS
        else:
            robot.disconnect()
            return False

        print(f"🚀 执行动作: [{action_type}]")
        robot.send_action(target_positions)
        
        # 动作等待时间
        wait_time = 1.5 if action_type in ["左转", "右转"] else 2.0
        time.sleep(wait_time)

        robot.disconnect()
        print(f"✅ 完成")
        return True

    except Exception as e:
        print(f"❌ 机械臂错误: {str(e)}")
        try: robot.disconnect()
        except: pass
        return False


def query_deepseek(prompt):
    """DeepSeek 解析 (备用方案)"""
    formatted_prompt = f"用户指令：{prompt}\n请只输出：左转/右转/中间/未知\n不要解释。"
    
    data = {
        "model": "deepseek-coder:1.3b",
        "prompt": formatted_prompt,
        "stream": False,
        "temperature": 0.1
    }

    try:
        response = requests.post(OLLAMA_API_URL, json=data, timeout=3)
        if response.status_code == 200:
            output = response.json().get("response", "").strip()
            for cmd in ["左转", "右转", "中间"]:
                if cmd in output: return cmd
    except:
        pass # 如果报错直接忽略，返回下面的默认值
    return "无效指令"


def parse_command(recognized_text):
    """
    指令解析：繁体转简体 + 模糊匹配 + 关键词库
    """
    text = recognized_text.lower().strip()
    text = re.sub(r'[^\w\s]', '', text) # 去符号
    
    # 🌟 关键修复：繁体转简体 🌟
    text = text.replace('轉', '转').replace('間', '间').replace('嚮', '向')
    
    print(f"🧠 解析文本: [{text}]")

    quick_commands = {
        "左转": [
            "左转", "向左", "往左", "左边", "left", 
            "左侧", "左移", "向佐", "往佐"
        ],
        "右转": [
            "右转", "向右", "往右", "右边", "right", 
            "右侧", "右移", "向又", "往又"
        ], 
        "中间": [
            "中间", "归位", "回中", "复位", "center", "home",
            "向中", "往中", "去中间", "正中间", 
            "中建", "终点", "重点", "居中"
        ]
    }
    
    # 1. 关键词匹配
    for action, keywords in quick_commands.items():
        for keyword in keywords:
            if keyword in text:
                print(f"⚡ 匹配成功: '{keyword}' -> {action}")
                return action
    
    # 2. 模糊逻辑
    if "中" in text and any(x in text for x in ["向", "转", "回", "去", "归"]):
        print(f"⚡ 模糊推断: '{text}' -> 中间")
        return "中间"
        
    # 3. 如果太短且没匹配到，直接无效
    if len(text) < 2:
        return "无效指令"

    # 4. 最后尝试大模型 (如果服务开了的话)
    print("🤖 尝试 DeepSeek...")
    return query_deepseek(text)


def real_time_voice_assistant():
    """主程序"""
    try:
        while True:
            print("\n" + "="*40)
            print("🎤 按回车录音 (1.5秒)...")
            input() 
            
            # 录音 1.5 秒
            audio_data = record_audio_fixed(duration=1.5)

            # 识别
            start_time = time.time()
            result = whisper_model.transcribe(audio_data, language="zh", fp16=False)
            text = result["text"].strip()
            print(f"🗣️ 听到: {text} ({time.time() - start_time:.2f}s)")

            if not text:
                continue

            # 解析 & 执行
            command = parse_command(text)
            if command in ["左转", "右转", "中间"]:
                control_robot(command)
            else:
                print("🤷‍♂️ 无效指令")

    except KeyboardInterrupt:
        print("\n👋 程序退出")
    except Exception as e:
        print(f"\n❌ 错误: {e}")

if __name__ == "__main__":
    print("🤖 SO101 语音助手 (1.5s版)")
    real_time_voice_assistant()