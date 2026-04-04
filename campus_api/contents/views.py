# 导入Django REST Framework的核心类，用于构建API接口
from django.db import transaction
from django.http import JsonResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from config_api.settings import ZHIPUAI_API_KEY, ZHIPUAI_API_URL, ZHIPUAI_ASSISTANT_ID

# 从项目配置中导入智谱AI的密钥和接口地址
from config_api.settings import ZHIPUAI_API_KEY, ZHIPUAI_API_URL

# 导入Python内置的requests库，用于发送HTTP请求（调用智谱AI接口）
import requests
import json
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from contents.models import VIPRechargeOrder, UserVIP, User, VIPLevel

# 新增：小程序登录相关配置（替换为你的小程序真实信息）
WX_APPID = "wx9a61ed606abd87bc"
WX_SECRET = "4f20856731e20758a7c5437bca97a3f0"
WX_LOGIN_URL = "https://api.weixin.qq.com/sns/jscode2session"


# --- 辅助函数：延迟导入模型，避免循环引用问题 ---
def _get_generated_content_model():
    """获取用于存储“AI生成内容”的数据库模型"""
    from .models import AIGeneratedContent
    return AIGeneratedContent


def _get_optimized_content_model():
    """获取用于存储“AI优化内容”的数据库模型"""
    from .models import AIOptimizedContent
    return AIOptimizedContent


# --- VIP相关模型延迟导入函数 ---
def _get_vip_level_model():
    """获取VIP等级模型"""
    from .models import VIPLevel
    return VIPLevel


def _get_user_vip_model():
    """获取用户VIP信息模型"""
    from .models import UserVIP
    return UserVIP


def _get_vip_recharge_order_model():
    """获取VIP充值订单模型"""
    from .models import VIPRechargeOrder
    return VIPRechargeOrder


# --- 新增：用户模型延迟导入 ---
def _get_user_model():
    """获取用户基础信息模型（存储openid/user_id映射）"""
    from .models import User
    return User


# ==============================================================================
# 【新增接口】小程序用户登录接口（修复500错误+添加csrf_exempt）
# ==============================================================================
@method_decorator(csrf_exempt, name='dispatch')  # 关键：添加csrf豁免
class UserLoginView(APIView):
    """
    小程序登录接口：接收code，换取openid并生成唯一user_id
    请求方式：POST
    请求地址：/api/user/login/
    请求参数：{code: 小程序登录code, anonymous: 是否匿名}
    返回格式：{success: True/False, msg: 提示信息, user_id: 唯一用户标识}
    """

    def post(self, request):
        try:
            # 1. 获取前端传参
            code = request.data.get("code")
            anonymous = request.data.get("anonymous", True)

            # 2. 校验code必填
            if not code:
                return Response({
                    "success": False,
                    "msg": "缺少小程序登录code",
                    "user_id": ""
                }, status=200)  # 改500为200，前端能拿到错误信息

            # 3. 调用微信接口换取openid（添加异常捕获）
            try:
                wx_res = requests.get(
                    WX_LOGIN_URL,
                    params={
                        "appid": WX_APPID,
                        "secret": WX_SECRET,
                        "js_code": code,
                        "grant_type": "authorization_code"
                    },
                    timeout=10
                )
                wx_res.raise_for_status()  # 触发HTTP错误
                wx_data = wx_res.json()
            except requests.exceptions.RequestException as e:
                # 微信接口调用失败时的友好返回
                error_msg = f"微信接口调用失败：{str(e)}"
                if hasattr(wx_res, 'text'):
                    error_msg += f" | 微信返回：{wx_res.text}"
                return Response({
                    "success": False,
                    "msg": error_msg,
                    "user_id": ""
                }, status=200)

            # 4. 处理微信接口返回结果
            if "errcode" in wx_data and wx_data["errcode"] != 0:
                return Response({
                    "success": False,
                    "msg": f"微信登录失败：{wx_data['errmsg']}",
                    "user_id": ""
                }, status=200)

            openid = wx_data.get("openid")
            if not openid:
                return Response({
                    "success": False,
                    "msg": "未获取到用户openid",
                    "user_id": ""
                }, status=200)

            # 5. 延迟导入用户模型
            User = _get_user_model()

            # 6. 查询/创建用户记录（用openid关联user_id）
            user, created = User.objects.get_or_create(
                openid=openid,
                defaults={
                    "user_id": str(uuid.uuid4()).replace("-", ""),  # 生成唯一user_id
                    "is_anonymous": anonymous,
                    "create_time": datetime.now()
                }
            )

            # 7. 返回登录结果
            return Response({
                "success": True,
                "msg": "登录成功",
                "user_id": user.user_id,
                "is_new_user": created  # 标记是否是新用户
            }, status=200)

        except Exception as e:
            # 捕获所有异常，返回友好提示
            print(f"登录接口全局异常：{str(e)}")  # 打印到终端方便排查
            return Response({
                "success": False,
                "msg": f"登录异常：{str(e)}",
                "user_id": ""
            }, status=200)  # 关键：改500为200，避免前端显示服务器错误


# ==============================================================================
# 【接口一】文案生成接口
# ==============================================================================
class ChatGLMGenerateView(APIView):
    """
    处理文案生成请求的接口
    请求方式：POST
    请求地址：/api/chatglm/generate/
    """

    def post(self, request):
        """处理POST请求的核心逻辑"""
        # 1. 从前端请求中获取参数
        user_prompt = request.data.get("user_prompt", "生成一条校园讲座通知")
        temperature = request.data.get("temperature", 1.0)

        # 2. 构造调用智谱AI API所需的数据
        headers = {
            "Authorization": f"Bearer {ZHIPUAI_API_KEY}",
            "Content-Type": "application/json",
        }

        request_body = {
            "assistant_id": ZHIPUAI_ASSISTANT_ID,  # 这里！！不是agent_id！！
            "user_id": "test_user",
            "stream": False,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": user_prompt
                        }
                    ]
                }
            ]
        }

        # 3. 发送请求给智谱AI，并处理响应
        try:
            response = requests.post(
                url=ZHIPUAI_API_URL,
                headers=headers,
                json=request_body,
                timeout=60
            )
            response.raise_for_status()
            ai_result = response.json()

        except requests.exceptions.RequestException as e:
            error_detail = response.text if 'response' in locals() else str(e)
            return Response({
                "success": False,
                "error": f"调用智谱AI失败：{str(e)}",
                "detail": error_detail
            }, status=502)

        # 4. 解析AI返回的结果
        ai_content = ai_result.get("choices", [{}])[0].get("message", {}).get("content", "").strip()

        if not ai_content:
            return Response({
                "success": False,
                "error": "AI未返回有效内容",
                "detail": ai_result
            }, status=500)

        # 5. 将生成的结果存储到数据库
        try:
            AIGeneratedContent = _get_generated_content_model()
            AIGeneratedContent.objects.create(
                user_prompt=user_prompt,
                ai_content=ai_content,
                temperature=temperature,
                model="hunyuan-light"
            )
        except Exception as e:
            return Response({
                "success": False,
                "error": f"存储结果到数据库失败：{str(e)}"
            }, status=500)

        # 6. 构造并返回最终的响应
        return Response({
            "success": True,
            "data": {
                "user_prompt": user_prompt,
                "ai_content": ai_content,
                "temperature": temperature
            }
        })


# ==============================================================================
# 【接口二】文案优化接口
# ==============================================================================
class ChatGLMOptimizeView(APIView):
    """
    处理文案优化请求的接口
    请求方式：POST
    请求地址：/api/chatglm/optimize/
    """

    def post(self, request):
        """处理POST请求的核心逻辑"""
        # 1. 从前端请求中获取参数
        original_text = request.data.get("original_text", "")
        style = request.data.get("style", "professional")
        focus = request.data.get("focus", [])
        length_control = request.data.get("length_control", "keep")
        target_audience = request.data.get("target_audience", "students")

        # 基础校验：原始文案不能为空
        if not original_text.strip():
            return Response({
                "success": False,
                "error": "原始文案不能为空"
            }, status=400)

        # 2. 构造详细的提示词给AI
        user_prompt = f"""
        你是一位专业的文案优化助手。请根据以下要求优化用户提供的中文文案。

        **原始文案：**
        {original_text}

        **优化要求：**
        1. **风格：** {style}。如果是“creative”或“创意”，请用生动、有趣、网络化的中文表达；如果是“professional”或“专业”，请用正式、严谨的中文表达。
        2. **重点：** {', '.join(focus) if focus else '请综合优化'}。
        3. **目标受众：** {target_audience}。
        4. **字数控制：** {length_control}。

        **输出格式：**
        请返回一个JSON对象，包含两个字段：
        - `optimized_content`: 优化后的中文文案。请只返回纯文本，不要包含任何Markdown格式（如**加粗**、`代码`等）。
        - `notes`: 优化说明，用中文分点说明你做了哪些修改以及为什么。

        **重要提示：**
        - 必须使用中文进行优化和解释。
        - 优化后的文案要自然流畅，符合中文表达习惯。
        - 不要在返回结果中添加任何额外的解释或沟通文字，只需返回一个纯净的JSON对象。
        """

        # 3. 构造调用智谱AI的请求头和请求体
        headers = {
            "Authorization": f"Bearer {ZHIPUAI_API_KEY}",
            "Content-Type": "application/json"
        }
        request_body = {
            "assistant_id": ZHIPUAI_ASSISTANT_ID,
            "user_id": "test_user",
            "stream": False,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": user_prompt
                        }
                    ]
                }
            ]
        }

        # 4. 调用智谱AI接口
        try:
            response = requests.post(
                url=ZHIPUAI_API_URL,
                headers=headers,
                json=request_body,
                timeout=60
            )
            response.raise_for_status()
            ai_result = response.json()
        except requests.exceptions.RequestException as e:
            error_detail = response.text if 'response' in locals() else str(e)
            return Response({
                "success": False,
                "error": f"调用AI失败：{str(e)}",
                "detail": error_detail
            }, status=502)

        # 5. 解析AI返回的结果
        ai_raw_content = ai_result.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
        # 清理AI返回的内容（去除```json标记）
        if '```json' in ai_raw_content:
            ai_json_str = ai_raw_content.split('```json')[1].split('```')[0].strip()
        else:
            ai_json_str = ai_raw_content

        # 解析JSON
        try:
            ai_optimized_data = json.loads(ai_json_str)
            optimized_content = ai_optimized_data.get("optimized_content", "").strip()
            notes = ai_optimized_data.get("notes", "").strip()
            if not optimized_content:
                raise ValueError("优化后的文案为空")
        except (json.JSONDecodeError, ValueError) as e:
            return Response({
                "success": False,
                "error": f"AI返回内容有问题：{str(e)}",
                "detail": ai_raw_content
            }, status=500)

        # 6. 把优化结果存到数据库
        try:
            AIOptimizedContent = _get_optimized_content_model()
            AIOptimizedContent.objects.create(
                original_text=original_text,
                optimized_content=optimized_content,
                style=style,
                focus=json.dumps(focus),
                length_control=length_control,
                target_audience=target_audience,
                model="hunyuan-light"
            )
        except Exception as e:
            print(f"存数据库失败：{str(e)}")

        # 7. 返回优化结果给前端
        return Response({
            "success": True,
            "data": {
                "optimized_content": optimized_content,
                "notes": notes
            }
        })


# ==============================================================================
# 【VIP接口一】VIP等级列表接口
# ==============================================================================
class VIPLevelListView(APIView):
    """
    VIP等级列表接口：小程序获取所有VIP套餐数据
    请求方式：GET
    请求地址：/api/vip/levels/
    返回格式：{code:200, msg:"成功", data:[{id, name, price, duration, privileges}]}
    """

    def get(self, request):
        try:
            VIPLevel = _get_vip_level_model()
            # 查询所有VIP等级，只返回小程序需要的字段
            vip_levels = VIPLevel.objects.all().values(
                "id", "name", "price", "duration", "privileges",
                "daily_generate_limit", "daily_optimize_limit"
            )
            # 转换Decimal类型为float（前端更好处理）
            vip_list = []
            for item in vip_levels:
                item["price"] = float(item["price"])
                vip_list.append(item)

            return Response({
                "code": 200,
                "msg": "成功",
                "data": vip_list
            })
        except Exception as e:
            return Response({
                "code": 500,
                "msg": f"获取VIP套餐失败：{str(e)}",
                "data": []
            }, status=500)


# ==============================================================================
# 【VIP接口二】生成VIP充值订单接口（添加csrf豁免）
# ==============================================================================
@method_decorator(csrf_exempt, name='dispatch')
class VIPRechargeView(APIView):
    """
    生成VIP充值订单接口：小程序选择VIP后生成订单
    请求方式：POST
    请求地址：/api/vip/recharge/
    请求参数：{user_id: "用户标识", vip_level_id: VIP等级ID}
    返回格式：{code:200, msg:"成功", data:{order_num, vip_name, pay_amount, duration}}
    """

    def post(self, request):
        # 1. 获取并校验请求参数
        user_id = request.data.get("user_id")
        vip_level_id = request.data.get("vip_level_id")

        if not user_id or not vip_level_id:
            return Response({
                "code": 400,
                "msg": "缺少用户ID或VIP等级ID",
                "data": {}
            }, status=200)

        try:
            # 2. 延迟导入模型
            VIPLevel = _get_vip_level_model()
            VIPRechargeOrder = _get_vip_recharge_order_model()
            User = _get_user_model()

            # 3. 校验VIP等级是否存在
            try:
                vip_level = VIPLevel.objects.get(id=vip_level_id)
            except VIPLevel.DoesNotExist:
                return Response({
                    "code": 404,
                    "msg": "VIP等级不存在",
                    "data": {}
                }, status=200)

            # 4. 确保用户存在（不存在则创建）
            user, created = User.objects.get_or_create(
                user_id=user_id,
                defaults={
                    "openid": f"temp_openid_{user_id}",
                    "is_anonymous": True,
                    "create_time": datetime.now()
                }
            )

            # 5. 生成唯一订单号
            order_num = f"VIP_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}"

            # 6. 创建充值订单记录（兼容is_paid字段）
            order = VIPRechargeOrder.objects.create(
                order_num=order_num,
                user_id=user_id,
                vip_level=vip_level,
                pay_amount=vip_level.price,
                status="pending",  # 初始状态：待支付
                is_paid=False,     # 新增：兼容支付状态字段
                pay_time=None      # 新增：支付时间默认空
            )

            # 7. 返回订单信息
            return Response({
                "code": 200,
                "msg": "订单生成成功",
                "data": {
                    "order_num": order_num,
                    "vip_name": vip_level.name,
                    "pay_amount": float(vip_level.price),
                    "duration": vip_level.duration,
                    "vip_level_id": vip_level.id
                }
            })
        except Exception as e:
            print(f"生成订单异常：{str(e)}")
            return Response({
                "code": 500,
                "msg": f"生成订单失败：{str(e)}",
                "data": {}
            }, status=200)


# ==============================================================================
# 【VIP接口三】用户VIP信息查询接口（添加csrf豁免）
# ==============================================================================
@method_decorator(csrf_exempt, name='dispatch')
class UserVIPInfoView(APIView):
    """
    用户VIP信息查询接口：小程序获取当前用户的VIP状态
    请求方式：POST
    请求地址：/api/vip/info/
    请求参数：{user_id: "用户标识"}
    返回格式：{code:200, msg:"成功", data:{is_vip, vip_level, expire_time}}
    """

    def post(self, request):
        # 1. 获取并校验用户ID
        user_id = request.data.get("user_id")
        if not user_id:
            return Response({
                "code": 400,
                "msg": "缺少用户ID",
                "data": {}
            }, status=200)

        try:
            # 2. 延迟导入模型
            UserVIP = _get_user_vip_model()
            VIPLevel = _get_vip_level_model()

            # 3. 获取或创建用户VIP记录（兼容user_id字段）
            user_vip, created = UserVIP.objects.get_or_create(
                user_id=user_id,
                defaults={
                    "is_vip": False,
                    "expire_time": None,
                    "total_recharge": 0.0
                }
            )

            # 4. 构造返回数据
            expire_time = ""
            vip_level_name = ""
            if user_vip.expire_time:
                expire_time = user_vip.expire_time.strftime("%Y-%m-%d %H:%M:%S")
            if user_vip.vip_level:
                vip_level_name = user_vip.vip_level.name

            # 兼容is_valid_vip方法（如果模型没有则模拟）
            is_valid = False
            if hasattr(user_vip, 'is_valid_vip'):
                is_valid = user_vip.is_valid_vip()
            else:
                if user_vip.is_vip and user_vip.expire_time and user_vip.expire_time > datetime.now():
                    is_valid = True

            return Response({
                "code": 200,
                "msg": "成功",
                "data": {
                    "is_vip": is_valid,
                    "vip_level": vip_level_name,
                    "expire_time": expire_time,
                    "total_recharge": float(user_vip.total_recharge) if user_vip.total_recharge else 0.0
                }
            })
        except Exception as e:
            print(f"查询VIP信息异常：{str(e)}")
            return Response({
                "code": 500,
                "msg": f"查询VIP信息失败：{str(e)}",
                "data": {}
            }, status=200)


# ==============================================================================
# 【新增接口】用户信息更新接口（可选，用于授权后更新昵称/头像）
# ==============================================================================
@method_decorator(csrf_exempt, name='dispatch')
class UserInfoUpdateView(APIView):
    """
    用户信息更新接口：更新用户昵称/头像
    请求方式：POST
    请求地址：/api/user/update/
    请求参数：{user_id: "用户标识", nickname: "昵称", avatar: "头像URL"}
    """

    def post(self, request):
        try:
            # 1. 获取参数
            user_id = request.data.get("user_id")
            nickname = request.data.get("nickname")
            avatar = request.data.get("avatar")

            # 2. 校验参数
            if not user_id:
                return Response({
                    "success": False,
                    "msg": "缺少用户ID"
                }, status=200)

            # 3. 延迟导入用户模型
            User = _get_user_model()

            # 4. 更新用户信息
            user = User.objects.filter(user_id=user_id).first()
            if not user:
                return Response({
                    "success": False,
                    "msg": "用户不存在"
                }, status=200)

            update_data = {}
            if nickname:
                update_data["nickname"] = nickname
            if avatar:
                update_data["avatar"] = avatar
            if update_data:
                update_data["is_anonymous"] = False
                User.objects.filter(user_id=user_id).update(**update_data)

            return Response({
                "success": True,
                "msg": "用户信息更新成功"
            })
        except Exception as e:
            print(f"更新用户信息异常：{str(e)}")
            return Response({
                "success": False,
                "msg": f"更新用户信息失败：{str(e)}"
            }, status=200)


# ========== 新增：支付回调接口（核心改is_paid）==========
@method_decorator(csrf_exempt, name='dispatch')
class VIPPayCallbackView(APIView):
    @transaction.atomic  # 保证改单和开VIP一起完成
    def post(self, request):
        try:
            # 1. 接收前端传的订单号和用户ID
            order_num = request.data.get("order_num")
            user_id = request.data.get("user_id")

            # 校验参数
            if not order_num or not user_id:
                return JsonResponse({
                    "code": 400,
                    "data": {},
                    "msg": "缺少订单号或用户ID"
                })

            # 2. 找到要改的订单
            VIPRechargeOrder = _get_vip_recharge_order_model()
            try:
                order = VIPRechargeOrder.objects.get(order_num=order_num, user_id=user_id)
            except VIPRechargeOrder.DoesNotExist:
                return JsonResponse({
                    "code": 404,
                    "data": {},
                    "msg": "订单不存在"
                })

            # 防止重复支付
            if order.is_paid:
                return JsonResponse({
                    "code": 200,
                    "data": {},
                    "msg": "订单已支付，无需重复操作"
                })

            # ========== 核心：把is_paid改成True ==========
            order.is_paid = True  # 改支付状态
            order.pay_time = datetime.now()  # 记录支付时间
            order.status = "paid"  # 同步更新status字段
            order.save()  # 保存修改
            # ==============================================

            # 3. 自动开通VIP（兼容User和UserVIP模型）
            User = _get_user_model()
            UserVIP = _get_user_vip_model()
            VIPLevel = _get_vip_level_model()

            # 3.1 确保用户存在（不存在则创建）
            user, created = User.objects.get_or_create(
                user_id=user_id,
                defaults={
                    "openid": f"temp_openid_{user_id}",
                    "is_anonymous": True,
                    "create_time": datetime.now()
                }
            )

            # 3.2 获取VIP等级
            vip_level = order.vip_level  # 直接用订单关联的vip_level

            # 3.3 创建/更新用户VIP记录
            user_vip, created = UserVIP.objects.get_or_create(
                user_id=user_id,  # 用user_id关联，兼容你的模型
                defaults={
                    "is_vip": False,
                    "vip_level": vip_level,
                    "expire_time": None,
                    "total_recharge": 0.0
                }
            )

            # 3.4 计算过期时间
            duration = order.duration if hasattr(order, 'duration') else vip_level.duration
            expire_time = datetime.now() + timedelta(days=duration)

            # 3.5 更新VIP状态
            user_vip.is_vip = True
            user_vip.vip_level = vip_level
            user_vip.expire_time = expire_time
            user_vip.total_recharge += Decimal(str(order.pay_amount))
            user_vip.save()

            return JsonResponse({
                "code": 200,
                "data": {
                    "is_vip": True,
                    "vip_level": vip_level.name,
                    "expire_time": expire_time.strftime("%Y-%m-%d")
                },
                "msg": "支付成功！is_paid已改为True"
            })
        except Exception as e:
            print(f"支付回调异常：{str(e)}")
            return JsonResponse({
                "code": 500,
                "data": {},
                "msg": f"操作失败：{str(e)}"
            })
# ========== 新增结束 ==========