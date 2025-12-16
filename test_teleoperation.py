# 主臂路径（teleoperators目录，对应SO101Leader类）
from lerobot.teleoperators.so101_leader.so101_leader import SO101Leader
from lerobot.teleoperators.so101_leader.config_so101_leader import SO101LeaderConfig

# 从臂路径（robots目录，根据实际文件结构）
from lerobot.robots.so101_follower.so101_follower import SO101Follower
from lerobot.robots.so101_follower.config_so101_follower import SO101FollowerConfig

import time

import lerobot
import os

print("--------------------------------------------------")
print("🔍 真相大白：Python 到底在用哪里的 lerobot？")
print(f"📂 实际加载路径: {os.path.dirname(lerobot.__file__)}")
print("--------------------------------------------------")
print("🤖 测试主从臂联动\n")

# 连接主臂（使用主臂配置）
leader_config = SO101LeaderConfig(port="COM8", id="my_leader_arm")
leader = SO101Leader(leader_config)
leader.connect()
print("✅ 主臂已连接")

# 连接从臂（使用从臂配置）
follower_config = SO101FollowerConfig(port="COM7", id="my_follower_arm")
follower = SO101Follower(follower_config)
follower.connect()
print("✅ 从臂已连接\n")

print("现在移动主臂，从臂会跟随...\n按 Ctrl+C 停止\n")
try:
    while True:
        # 1. 读取主臂位置：使用SO101Leader类的get_action()方法
        # 返回格式为 {"shoulder_pan.pos": 值, "shoulder_lift.pos": 值, ..., "gripper.pos": 值}
        leader_action = leader.get_action()
        
        # 2. （关键）确保从臂接收的数据格式与主臂返回一致
        # 若从臂send_action需要相同的键名（如"shoulder_pan.pos"），可直接传入；若需调整键名，需在此处映射
        # 示例：若从臂键名无".pos"后缀，可添加映射（根据从臂SO101Follower类的action_features调整）
        # follower_action = {k.replace(".pos", ""): v for k, v in leader_action.items()}
        # 此处先默认主从格式一致，直接传入
        follower.send_action(leader_action)
        
        time.sleep(0.01)  # 100Hz控制频率
        
except KeyboardInterrupt:
    print("\n\n✅ 测试结束")
    leader.disconnect()
    follower.disconnect()
except Exception as e:
    # 捕获其他异常（如数据格式不匹配），方便排查问题
    print(f"\n❌ 运行出错：{str(e)}")
    leader.disconnect()
    follower.disconnect()