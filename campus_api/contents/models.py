from django.db import models
from datetime import datetime
import uuid

# ========== 新增：可序列化的默认值函数 ==========
def generate_user_id():
    """生成唯一user_id（替换lambda，支持迁移序列化）"""
    return str(uuid.uuid4()).replace("-", "")

def generate_order_num():
    """生成唯一订单号（替换lambda，支持迁移序列化）"""
    return f"VIP{datetime.now().strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6]}"

# ==============================================================================
# 0. 小程序用户基础模型
# ==============================================================================
class User(models.Model):
    """
    小程序用户基础信息模型
    用于存储微信openid、唯一user_id、昵称/头像等核心信息
    """
    openid = models.CharField(max_length=100, unique=True, null=True, blank=True, verbose_name="微信OpenID")
    # 关键修改：用普通函数替换lambda
    user_id = models.CharField(max_length=64, unique=True, default=generate_user_id, verbose_name="唯一用户标识")
    nickname = models.CharField(max_length=100, null=True, blank=True, verbose_name="用户昵称")
    avatar = models.URLField(null=True, blank=True, verbose_name="用户头像URL")
    is_anonymous = models.BooleanField(default=True, verbose_name="是否匿名")
    create_time = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    update_time = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        db_table = "contents_user"  # 强制指定表名
        verbose_name = "小程序用户"
        verbose_name_plural = "小程序用户"
        ordering = ['-create_time']

    def __str__(self):
        return f"{self.nickname or '匿名用户'} ({self.user_id})"

# ==============================================================================
# 1. 基础文案模型 (原有模型保留)
# ==============================================================================
class Content(models.Model):
    """
    用于存储和展示校园文案的基础模型。
    这可以是管理员发布的官方通知、活动策划等。
    """
    title = models.CharField(max_length=255, verbose_name="文案标题")
    content = models.TextField(verbose_name="文案内容")
    type = models.CharField(max_length=50, verbose_name="文案类型")
    time = models.DateField(verbose_name="发布日期")
    views = models.IntegerField(default=0, verbose_name="浏览量")
    likes = models.IntegerField(default=0, verbose_name="点赞数")
    author = models.CharField(max_length=50, verbose_name="发布者")
    create_time = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")

    class Meta:
        verbose_name = "校园文案"
        verbose_name_plural = "校园文案"
        ordering = ['-create_time']

    def __str__(self):
        return self.title

# ==============================================================================
# 2. AI 生成内容模型 (新增用户关联)
# ==============================================================================
class AIGeneratedContent(models.Model):
    """
    专门用于存储用户通过 AI 生成功能所创建的文案记录。
    """
    user_id = models.CharField(max_length=64, verbose_name="用户标识", null=True, blank=True)
    user_prompt = models.TextField(verbose_name="用户输入的需求")
    ai_content = models.TextField(verbose_name="智谱AI返回的文案")
    temperature = models.FloatField(default=1.0, verbose_name="生成温度（0-2）")
    model = models.CharField(max_length=100, default="glm-4-flash-250414", verbose_name="AI模型版本")
    create_time = models.DateTimeField(auto_now_add=True, verbose_name="生成时间")

    class Meta:
        verbose_name = "AI生成文案记录"
        verbose_name_plural = "AI生成文案记录"
        ordering = ['-create_time']

    def __str__(self):
        return f"AI生成: {self.user_prompt[:20]}..."

# ==============================================================================
# 3. AI 优化内容模型 (新增用户关联)
# ==============================================================================
class AIOptimizedContent(models.Model):
    """
    专门用于存储用户通过 AI 优化功能所产生的记录。
    """
    user_id = models.CharField(max_length=64, verbose_name="用户标识", null=True, blank=True)
    original_text = models.TextField(verbose_name="用户输入的原始文案")
    optimized_content = models.TextField(verbose_name="AI优化后的文案")
    style = models.CharField(max_length=20, default="professional", verbose_name="优化风格")
    focus = models.JSONField(default=list, verbose_name="优化重点")
    length_control = models.CharField(max_length=10, default="keep", verbose_name="长度控制")
    target_audience = models.CharField(max_length=10, default="students", verbose_name="目标受众")
    model = models.CharField(max_length=100, default="glm-4-flash-250414", verbose_name="AI模型版本")
    create_time = models.DateTimeField(auto_now_add=True, verbose_name="优化时间")

    class Meta:
        verbose_name = "AI优化文案记录"
        verbose_name_plural = "AI优化文案记录"
        ordering = ['-create_time']

    def __str__(self):
        return f"AI优化: {self.original_text[:20]}..."

# ==============================================================================
# 4. 用户收藏模型 (优化字段长度)
# ==============================================================================
class UserFavorite(models.Model):
    """
    用于记录用户收藏的文案。
    """
    user_id = models.CharField(max_length=64, verbose_name="用户标识")
    content_type = models.CharField(
        max_length=50,
        choices=[('Content', '校园文案'), ('AIGeneratedContent', 'AI生成文案')],
        verbose_name="收藏内容类型"
    )
    object_id = models.IntegerField(verbose_name="收藏对象ID")
    create_time = models.DateTimeField(auto_now_add=True, verbose_name="收藏时间")

    class Meta:
        verbose_name = "用户收藏"
        verbose_name_plural = "用户收藏"
        unique_together = ('user_id', 'content_type', 'object_id')

    def __str__(self):
        return f"{self.user_id} 收藏了 {self.content_type} (ID: {self.object_id})"

# ==============================================================================
# 5. 文案点赞模型 (优化字段长度)
# ==============================================================================
class ContentLike(models.Model):
    """
    用于记录用户对文案的点赞。
    """
    user_id = models.CharField(max_length=64, verbose_name="用户标识")
    content = models.ForeignKey(Content, on_delete=models.CASCADE, related_name='likes_set', verbose_name="点赞的文案")
    create_time = models.DateTimeField(auto_now_add=True, verbose_name="点赞时间")

    class Meta:
        verbose_name = "文案点赞"
        verbose_name_plural = "文案点赞"
        unique_together = ('user_id', 'content')

    def __str__(self):
        return f"{self.user_id} 点赞了 {self.content.title}"

# ==============================================================================
# 6. VIP等级模型 (原有模型保留)
# ==============================================================================
class VIPLevel(models.Model):
    """
    存储VIP等级、价格、有效期、权益等基础信息
    """
    level = models.IntegerField(verbose_name="VIP等级", unique=True)
    name = models.CharField(max_length=20, verbose_name="等级名称")
    price = models.DecimalField(verbose_name="价格(元)", max_digits=10, decimal_places=2)
    duration = models.IntegerField(verbose_name="有效期(天)")
    privileges = models.TextField(verbose_name="权益描述")
    daily_generate_limit = models.IntegerField(default=0, verbose_name="每日生成限额(0=无限)")
    daily_optimize_limit = models.IntegerField(default=0, verbose_name="每日优化限额(0=无限)")

    class Meta:
        verbose_name = "VIP等级配置"
        verbose_name_plural = "VIP等级配置"
        ordering = ['level']

    def __str__(self):
        return f"{self.name} (等级{self.level})"

# ==============================================================================
# 7. 用户VIP信息模型 (优化字段+补充方法)
# ==============================================================================
class UserVIP(models.Model):
    """
    记录每个用户的VIP状态、过期时间、充值记录关联等
    """
    user_id = models.CharField(max_length=64, verbose_name="用户标识", unique=True)
    vip_level = models.ForeignKey(
        VIPLevel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="当前VIP等级"
    )
    expire_time = models.DateTimeField(verbose_name="VIP过期时间", null=True, blank=True)
    total_recharge = models.DecimalField(
        verbose_name="累计充值金额(元)",
        max_digits=10,
        decimal_places=2,
        default=0.00
    )
    create_time = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    update_time = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        verbose_name = "用户VIP信息"
        verbose_name_plural = "用户VIP信息"
        ordering = ['-update_time']

    # 核心方法：判断用户是否为有效VIP
    def is_valid_vip(self):
        if not self.vip_level or not self.expire_time:
            return False
        return self.expire_time > datetime.now()

    # 新增：简化VIP信息返回（适配前端接口）
    def to_dict(self):
        return {
            "is_vip": self.is_valid_vip(),
            "vip_level": self.vip_level.name if self.vip_level else "",
            "expire_time": self.expire_time.strftime("%Y-%m-%d %H:%M:%S") if self.expire_time else "",
            "daily_quota": {
                "generate": self.vip_level.daily_generate_limit if self.vip_level else 10,
                "optimize": self.vip_level.daily_optimize_limit if self.vip_level else 10
            },
            "used_today": {
                "generate": 0,
                "optimize": 0
            }
        }

    def __str__(self):
        vip_status = "有效" if self.is_valid_vip() else "过期/未开通"
        return f"{self.user_id} - {self.vip_level.name if self.vip_level else '无VIP'} ({vip_status})"

# ==============================================================================
# 8. VIP充值订单模型 (优化字段+补充方法)
# ==============================================================================
class VIPRechargeOrder(models.Model):
    """
    记录用户VIP充值订单，用于对接支付、对账、回调处理
    """
    # 订单状态枚举
    ORDER_STATUS = (
        ('pending', '待支付'),
        ('paid', '已支付'),
        ('failed', '支付失败'),
        ('refunded', '已退款'),
    )
    # 关键修改：用普通函数替换lambda
    order_num = models.CharField(max_length=50, verbose_name="订单编号", unique=True, default=generate_order_num)
    user_id = models.CharField(max_length=64, verbose_name="用户标识")
    vip_level = models.ForeignKey(VIPLevel, on_delete=models.CASCADE, verbose_name="充值VIP等级")
    pay_amount = models.DecimalField(verbose_name="支付金额(元)", max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=10,
        choices=ORDER_STATUS,
        default='pending',
        verbose_name="订单状态"
    )
    pay_platform = models.CharField(max_length=20, blank=True, null=True, verbose_name="支付平台")
    pay_time = models.DateTimeField(blank=True, null=True, verbose_name="支付时间")
    is_paid = models.BooleanField(default=False, verbose_name="是否支付")
    transaction_id = models.CharField(max_length=100, blank=True, null=True, verbose_name="支付平台交易号")
    create_time = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    update_time = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        verbose_name = "VIP充值订单"
        verbose_name_plural = "VIP充值订单"
        ordering = ['-create_time']

    # 新增：订单信息转字典（适配前端接口）
    def to_dict(self):
        return {
            "order_num": self.order_num,
            "user_id": self.user_id,
            "vip_level_id": self.vip_level.id,
            "vip_name": self.vip_level.name,
            "pay_amount": float(self.pay_amount),
            "status": self.status,
            "status_text": self.get_status_display(),
            "duration": self.vip_level.duration,
            "create_time": self.create_time.strftime("%Y-%m-%d %H:%M:%S")
        }

    def __str__(self):
        return f"{self.order_num} - {self.user_id} - {self.get_status_display()}"