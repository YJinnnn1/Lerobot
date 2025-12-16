import logging
import time
from functools import cached_property
from typing import Any

from lerobot.cameras.utils import make_cameras_from_configs
from lerobot.motors import Motor, MotorCalibration, MotorNormMode
from lerobot.motors.feetech import FeetechMotorsBus, OperatingMode
from lerobot.utils.errors import DeviceAlreadyConnectedError, DeviceNotConnectedError
from ..robot import Robot
from ..utils import ensure_safe_goal_position
from .config_so101_follower import SO101FollowerConfig

logger = logging.getLogger(__name__)

class SO101Follower(Robot):
    """
    SO-101 机械臂驱动类 (Follower/从臂)
    负责处理底层电机通信、传感器读取和动作执行。
    """
    config_class = SO101FollowerConfig
    name = "so101_follower"

    # ==========================================
    # ⚙️ 硬件参数配置 (提高可读性)
    # ==========================================
    # 机械臂使用的串口号
    ROBOT_PORT = "COM7" 

    # 电机控制参数 (PID)
    # P: 比例增益 (越小越柔顺，太大容易抖动)
    MOTOR_P_COEF = 16 
    MOTOR_I_COEF = 0
    MOTOR_D_COEF = 32

    # 夹爪(Gripper)保护参数 - 防止烧毁电机
    GRIPPER_MAX_TORQUE = 500      # 最大扭矩限制 (50%)
    GRIPPER_PROTECT_CURRENT = 250 # 保护电流 (50%)
    GRIPPER_OVERLOAD_TORQUE = 25  # 过载后的保持扭矩

    def __init__(self, config: SO101FollowerConfig):
        super().__init__(config)
        self.config = config
        
        # 决定是使用角度(Degrees)还是归一化数值(-100到100)
        norm_mode = MotorNormMode.DEGREES if config.use_degrees else MotorNormMode.RANGE_M100_100
        
        # 初始化总线和电机映射
        self.bus = FeetechMotorsBus(
            port=self.ROBOT_PORT,
            motors={
                "shoulder_pan":  Motor(1, "sts3215", norm_mode),
                "shoulder_lift": Motor(2, "sts3215", norm_mode),
                "elbow_flex":    Motor(3, "sts3215", norm_mode),
                "wrist_flex":    Motor(4, "sts3215", norm_mode),
                "wrist_roll":    Motor(5, "sts3215", norm_mode),
                "gripper":       Motor(6, "sts3215", MotorNormMode.RANGE_0_100),
            },
            calibration=self.calibration,
        )
        # 初始化摄像头
        self.cameras = make_cameras_from_configs(config.cameras)

    # ==========================================
    # 🔌 连接与配置逻辑
    # ==========================================
    def connect(self, calibrate: bool = True) -> None:
        """连接机械臂并初始化"""
        if self.is_connected:
            raise DeviceAlreadyConnectedError(f"{self} 已经连接了")

        self.bus.connect()
        
        # 检查是否需要校准
        if not self.is_calibrated and calibrate:
            logger.info("未找到校准文件或校准数据不匹配，需要校准...")
            self.calibrate()

        for cam in self.cameras.values():
            cam.connect()

        self.configure() # 应用PID和扭矩设置
        logger.info(f"✅ {self.name} 连接成功")

    def configure(self) -> None:
        """配置电机参数 (PID, 保护模式等)"""
        with self.bus.torque_disabled(): # 配置时必须关闭扭矩
            self.bus.configure_motors()
            
            for motor_name in self.bus.motors:
                # 设置位置模式
                self.bus.write("Operating_Mode", motor_name, OperatingMode.POSITION.value)
                # 设置 PID 更加柔顺
                self.bus.write("P_Coefficient", motor_name, self.MOTOR_P_COEF)
                self.bus.write("I_Coefficient", motor_name, self.MOTOR_I_COEF)
                self.bus.write("D_Coefficient", motor_name, self.MOTOR_D_COEF)

                # 夹爪特殊保护设置
                if motor_name == "gripper":
                    self.bus.write("Max_Torque_Limit", motor_name, self.GRIPPER_MAX_TORQUE)
                    self.bus.write("Protection_Current", motor_name, self.GRIPPER_PROTECT_CURRENT)
                    self.bus.write("Overload_Torque", motor_name, self.GRIPPER_OVERLOAD_TORQUE)

    def disconnect(self):
        """断开连接"""
        if not self.is_connected:
            raise DeviceNotConnectedError(f"{self} 未连接")

        self.bus.disconnect(self.config.disable_torque_on_disconnect)
        for cam in self.cameras.values():
            cam.disconnect()

        logger.info(f"👋 {self} 已断开连接")

    # ==========================================
    # 🎮 核心控制逻辑 (读/写)
    # ==========================================
    def get_observation(self) -> dict[str, Any]:
        """读取当前状态 (电机角度 + 摄像头图像)"""
        if not self.is_connected:
            raise DeviceNotConnectedError(f"{self} 未连接")

        # 1. 读取电机位置
        start = time.perf_counter()
        obs_dict = self.bus.sync_read("Present_Position")
        # 格式化键名，例如: "shoulder_pan" -> "shoulder_pan.pos"
        obs_dict = {f"{motor}.pos": val for motor, val in obs_dict.items()}
        
        # 2. 读取摄像头 (如果有)
        for cam_key, cam in self.cameras.items():
            obs_dict[cam_key] = cam.async_read()

        return obs_dict

    def send_action(self, action: dict[str, Any]) -> dict[str, Any]:
        """发送动作指令给机械臂"""
        if not self.is_connected:
            raise DeviceNotConnectedError(f"{self} 未连接")

        # 过滤掉不属于位置控制的指令
        goal_pos = {key.removesuffix(".pos"): val for key, val in action.items() if key.endswith(".pos")}

        # 安全限制：防止突然大幅度移动 (Max Relative Target)
        if self.config.max_relative_target is not None:
            present_pos = self.bus.sync_read("Present_Position")
            goal_present_pos = {key: (g_pos, present_pos[key]) for key, g_pos in goal_pos.items()}
            goal_pos = ensure_safe_goal_position(goal_present_pos, self.config.max_relative_target)

        # 写入目标位置
        self.bus.sync_write("Goal_Position", goal_pos)
        return {f"{motor}.pos": val for motor, val in goal_pos.items()}

    # ==========================================
    # 🛠️ 属性与辅助功能 (LeRobot 框架必需)
    # ==========================================
    @property
    def is_connected(self) -> bool:
        return self.bus.is_connected and all(cam.is_connected for cam in self.cameras.values())

    @property
    def is_calibrated(self) -> bool:
        return self.bus.is_calibrated

    # 定义数据接口格式 (必须保留)
    @property
    def _motors_ft(self) -> dict[str, type]:
        return {f"{motor}.pos": float for motor in self.bus.motors}

    @property
    def _cameras_ft(self) -> dict[str, tuple]:
        return {cam: (self.config.cameras[cam].height, self.config.cameras[cam].width, 3) for cam in self.cameras}

    @cached_property
    def observation_features(self) -> dict[str, type | tuple]:
        return {**self._motors_ft, **self._cameras_ft}

    @cached_property
    def action_features(self) -> dict[str, type]:
        return self._motors_ft

    def calibrate(self) -> None:
        """
        校准流程。
        如果在初始化时找不到 calibration.json，或者用户强制要求校准，会运行此函数。
        """
        if self.calibration:
            user_input = input(f"按回车使用现有校准文件 (ID: {self.id})，或输入 'c' 重新校准: ")
            if user_input.strip().lower() != "c":
                logger.info(f"正在向电机写入现有校准数据...")
                self.bus.write_calibration(self.calibration)
                return

        logger.info(f"\n开始校准 {self.name} ...")
        self.bus.disable_torque()
        
        # 1. 设置工作模式
        for motor in self.bus.motors:
            self.bus.write("Operating_Mode", motor, OperatingMode.POSITION.value)

        # 2. 记录零点
        input(f"请手动将机械臂移动到【正中间位置】，然后按回车...")
        homing_offsets = self.bus.set_half_turn_homings()

        # 3. 记录最大最小范围
        print("请手动移动所有关节至其【极限位置】(最大/最小)...\n完成后按回车停止记录。")
        range_mins, range_maxes = self.bus.record_ranges_of_motion()

        # 4. 保存数据
        self.calibration = {}
        for motor, m in self.bus.motors.items():
            self.calibration[motor] = MotorCalibration(
                id=m.id,
                drive_mode=0,
                homing_offset=homing_offsets[motor],
                range_min=range_mins[motor],
                range_max=range_maxes[motor],
            )

        self.bus.write_calibration(self.calibration)
        self._save_calibration()
        print(f"校准完成！数据已保存至 {self.calibration_fpath}")