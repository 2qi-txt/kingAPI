from django.contrib import admin
from django.utils.html import format_html

# 导入所有模型（包含新增的User模型）
from .models import (
    User,  # 新增小程序用户模型
    Content, AIGeneratedContent, AIOptimizedContent,
    UserFavorite, ContentLike, VIPLevel, UserVIP, VIPRechargeOrder
)

# ==============================================================================
# 1. 小程序用户模型管理（新增）
# ==============================================================================
@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    """小程序用户后台管理配置"""
    # 列表展示字段
    list_display = ('user_id', 'openid', 'nickname', 'avatar_thumbnail', 'is_anonymous', 'create_time')
    # 搜索字段
    search_fields = ('user_id', 'openid', 'nickname')
    # 筛选字段
    list_filter = ('is_anonymous', 'create_time')
    # 只读字段（创建后不可修改）
    readonly_fields = ('user_id', 'openid', 'create_time', 'update_time')
    # 字段分组
    fieldsets = (
        ('用户标识', {
            'fields': ('user_id', 'openid')
        }),
        ('用户信息', {
            'fields': ('nickname', 'avatar', 'is_anonymous')
        }),
        ('时间信息', {
            'fields': ('create_time', 'update_time'),
            'classes': ('collapse',)  # 可折叠
        }),
    )

    # 自定义：头像缩略图展示
    def avatar_thumbnail(self, obj):
        if obj.avatar:
            return format_html('<img src="{}" width="50" height="50" style="border-radius: 50%;" />', obj.avatar)
        return '无头像'
    avatar_thumbnail.short_description = '头像'

# ==============================================================================
# 2. 原有基础模型管理（优化展示）
# ==============================================================================
@admin.register(Content)
class ContentAdmin(admin.ModelAdmin):
    """校园文案后台管理配置"""
    list_display = ('title', 'type', 'time', 'views', 'likes', 'author', 'create_time')
    search_fields = ('title', 'content', 'author', 'type')
    list_filter = ('type', 'time', 'create_time')
    readonly_fields = ('create_time',)
    fieldsets = (
        ('基础信息', {
            'fields': ('title', 'content', 'type', 'time', 'author')
        }),
        ('统计信息', {
            'fields': ('views', 'likes'),
            'classes': ('collapse',)
        }),
        ('系统信息', {
            'fields': ('create_time',),
            'classes': ('collapse',)
        }),
    )

@admin.register(AIGeneratedContent)
class AIGeneratedContentAdmin(admin.ModelAdmin):
    """AI生成文案后台管理配置"""
    list_display = ('short_user_prompt', 'temperature', 'model', 'create_time')
    search_fields = ('user_prompt', 'ai_content', 'model')
    list_filter = ('model', 'create_time')
    readonly_fields = ('create_time',)
    # 自定义：缩短用户需求展示
    def short_user_prompt(self, obj):
        return obj.user_prompt[:50] + '...' if len(obj.user_prompt) > 50 else obj.user_prompt
    short_user_prompt.short_description = '用户需求'

@admin.register(AIOptimizedContent)
class AIOptimizedContentAdmin(admin.ModelAdmin):
    """AI优化文案后台管理配置"""
    list_display = ('short_original_text', 'style', 'target_audience', 'create_time')
    search_fields = ('original_text', 'optimized_content', 'style')
    list_filter = ('style', 'target_audience', 'length_control', 'create_time')
    readonly_fields = ('create_time',)
    # 自定义：缩短原始文案展示
    def short_original_text(self, obj):
        return obj.original_text[:50] + '...' if len(obj.original_text) > 50 else obj.original_text
    short_original_text.short_description = '原始文案'

@admin.register(UserFavorite)
class UserFavoriteAdmin(admin.ModelAdmin):
    """用户收藏后台管理配置"""
    list_display = ('user_id', 'content_type', 'object_id', 'create_time')
    search_fields = ('user_id', 'content_type')
    list_filter = ('content_type', 'create_time')
    readonly_fields = ('create_time',)

@admin.register(ContentLike)
class ContentLikeAdmin(admin.ModelAdmin):
    """文案点赞后台管理配置"""
    list_display = ('user_id', 'content', 'create_time')
    search_fields = ('user_id', 'content__title')
    list_filter = ('create_time',)
    readonly_fields = ('create_time',)

# ==============================================================================
# 3. VIP相关模型管理（优化展示）
# ==============================================================================
@admin.register(VIPLevel)
class VIPLevelAdmin(admin.ModelAdmin):
    """VIP等级配置后台管理配置"""
    list_display = ('level', 'name', 'price', 'duration', 'daily_generate_limit', 'daily_optimize_limit', 'short_privileges')
    search_fields = ('name', 'privileges')
    list_filter = ('level',)
    ordering = ('level',)
    # 自定义：缩短权益描述展示
    def short_privileges(self, obj):
        return obj.privileges[:50] + '...' if len(obj.privileges) > 50 else obj.privileges
    short_privileges.short_description = '权益描述'

@admin.register(UserVIP)
class UserVIPAdmin(admin.ModelAdmin):
    """用户VIP信息后台管理配置"""
    list_display = ('user_id', 'vip_level', 'expire_time', 'is_vip_valid', 'total_recharge', 'update_time')
    search_fields = ('user_id', 'vip_level__name')
    list_filter = ('vip_level', 'update_time')
    readonly_fields = ('create_time', 'update_time')
    # 自定义：VIP有效性展示（红色/绿色标签）
    def is_vip_valid(self, obj):
        if obj.is_valid_vip():
            return format_html('<span style="color: green; font-weight: bold;">有效</span>')
        return format_html('<span style="color: red;">过期/未开通</span>')
    is_vip_valid.short_description = 'VIP状态'

@admin.register(VIPRechargeOrder)
class VIPRechargeOrderAdmin(admin.ModelAdmin):
    """VIP充值订单后台管理配置"""
    list_display = ('order_num', 'user_id', 'vip_level', 'pay_amount', 'status', 'pay_time', 'create_time')
    search_fields = ('order_num', 'user_id', 'transaction_id')
    list_filter = ('status', 'pay_platform', 'create_time')
    readonly_fields = ('order_num', 'create_time', 'update_time')
    # 状态标签自定义颜色
    def status(self, obj):
        color_map = {
            'pending': 'orange',
            'paid': 'green',
            'failed': 'red',
            'refunded': 'gray'
        }
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color_map.get(obj.status, 'black'),
            obj.get_status_display()
        )
    status.short_description = '订单状态'