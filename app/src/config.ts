/**
 * 应用配置文件
 * 统一管理应用名称和其他全局配置
 */

export const APP_CONFIG = {
  /** 应用名称 */
  name: '自学伴学助手',

  /** 应用名称首字母（用于 Logo） */
  nameInitial: '学',

  /** 应用描述 */
  description: '基于契约化自学体系 v2.1 的陪学助手，两种形态任选',

  /** 版本号 */
  version: '1.0.0',
};

/** 自学体系相关路径（Project012 产物，本机绝对路径） */
export const PATHS = {
  /** Skill 版安装目录（指针式协议文档体系） */
  skillDir: '/Users/xiacg/.workbuddy/skills/self-study-system',
  /** 学习记录库（records_dir 已初始化） */
  recordsDir: '/Users/xiacg/.workbuddy/self-study',
  /** 记录库配置文件 */
  configFile: '/Users/xiacg/.workbuddy/self-study/config.json',
};

export default APP_CONFIG;
