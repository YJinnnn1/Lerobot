from lerobot.robots.so101_follower.so101_follower import SO101Follower
from lerobot.robots.so101_follower.config_so101_follower import SO101FollowerConfig

def main():
    try:
        # 连接机械臂
        print("Connecting to the robotic arm...")
        config = SO101FollowerConfig(port="COM7", id="my_follower_arm")
        robot = SO101Follower(config)
        robot.connect()
        print("✅ Robotic arm connected successfully!\n")

        # 读取并记录初始位置
        print("=== Initial Joint Positions ===")
        initial_observation = robot.get_observation()
        for joint, pos in initial_observation.items():
            print(f"  {joint}: {pos:.2f}")
        print()

    except Exception as e:
        print(f"❌ An error occurred: {str(e)}")
    finally:
        # 确保断开连接
        if 'robot' in locals() and robot.is_connected:
            robot.disconnect()
            print("✅ Disconnected successfully")

if __name__ == "__main__":
    main()