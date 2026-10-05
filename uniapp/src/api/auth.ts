import { http } from './client';

export interface UserInfo {
  id: number;
  username: string;
  email?: string;
  is_superuser?: boolean;
  is_staff?: boolean;
  first_name?: string;
  last_name?: string;
}

export interface LoginResult extends UserInfo {
  token: string;
  session_key?: string;
}

export interface WechatLoginResult {
  token: string;
  is_new_user: boolean;
  user: UserInfo;
}

export const authApi = {
  /** 账号密码登录（小程序兜底通道，返回 Token） */
  login: (username: string, password: string) =>
    http.post<LoginResult>('/api/auth/login/', { username, password }, { auth: false }),

  /** 微信一键登录：wx.login 的 code 换 Token（code2session + openid 绑定） */
  wechatLogin: (code: string) =>
    http.post<WechatLoginResult>('/api/auth/wechat/login/', { code }, { auth: false }),

  /** 当前用户（Token 或会话均可） */
  me: () => http.get<UserInfo>('/api/auth/user/'),
};
