"""
URL configuration for config_api project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
# 1. 保留原有接口导入 + 新增VIP/用户登录接口导入
from contents.views import (
    ChatGLMGenerateView,
    ChatGLMOptimizeView,
    VIPLevelListView,  # VIP等级列表接口
    VIPRechargeView,   # VIP充值订单接口
    VIPPayCallbackView,
    UserVIPInfoView,   # 用户VIP信息查询接口
    UserLoginView,     # 小程序用户登录接口（新增）
    UserInfoUpdateView # 用户信息更新接口（新增）
)

urlpatterns = [
    path('admin/', admin.site.urls),
    # 原有文案生成/优化接口
    path('api/chatglm/generate/', ChatGLMGenerateView.as_view(), name='chatglm-generate'),
    path('api/chatglm/optimize/', ChatGLMOptimizeView.as_view(), name='chatglm-optimize'),

    # VIP相关接口路由
    path('api/vip/levels/', VIPLevelListView.as_view(), name='vip_levels'),
    path('api/vip/recharge/', VIPRechargeView.as_view(), name='vip_recharge'),
    path('api/vip/info/', UserVIPInfoView.as_view(), name='user_vip_info'),
    path('api/vip/pay/callback/', VIPPayCallbackView.as_view()),

    # 新增：小程序用户相关接口路由（解决登录问题核心）
    path('api/user/login/', UserLoginView.as_view(), name='user_login'),       # 小程序登录接口
    path('api/user/update/', UserInfoUpdateView.as_view(), name='user_update') # 用户信息更新接口（可选）
]