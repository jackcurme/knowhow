import hashlib
import uuid
import json
import time
from datetime import datetime, timedelta
from typing import Dict, Optional, Any
from urllib.parse import urlencode

try:
    from alipay import AliPay
except ImportError:
    AliPay = None

try:
    from wechatpayv3 import WeChatPayV3, WeChatPayType
except ImportError:
    WeChatPayV3 = None
    WeChatPayType = None

from config import Config
from database import DatabaseManager

class PaymentManager:
    def __init__(self):
        self.db = DatabaseManager()
        self.alipay_client = None
        self.wechat_client = None

        # Initialize payment clients
        self._init_alipay()
        self._init_wechat()

    def _init_alipay(self):
        """Initialize Alipay client"""
        if not AliPay or not Config.ALIPAY_APP_ID:
            print("支付宝支付未配置")
            return

        try:
            self.alipay_client = AliPay(
                appid=Config.ALIPAY_APP_ID,
                app_notify_url=None,  # Will be set per transaction
                app_private_key_string=Config.ALIPAY_PRIVATE_KEY,
                alipay_public_key_string=Config.ALIPAY_PUBLIC_KEY,
                sign_type="RSA2",
                debug=False  # Set to True for sandbox testing
            )
            print("支付宝客户端初始化成功")
        except Exception as e:
            print(f"支付宝客户端初始化失败：{str(e)}")

    def _init_wechat(self):
        """Initialize WeChat Pay client"""
        if not WeChatPayV3 or not Config.WECHAT_MCHID:
            print("微信支付未配置")
            return

        try:
            self.wechat_client = WeChatPayV3(
                wechatpay_type=WeChatPayType.NATIVE,  # QR code payment
                mchid=Config.WECHAT_MCHID,
                private_key=Config.WECHAT_PRIVATE_KEY,
                cert_serial_no=Config.WECHAT_CERT_SERIAL_NO,
                appid=Config.WECHAT_MCHID,  # For now, use mchid as appid
                apiv3_key="your-apiv3-key",  # Should be in config
                notify_url=""  # Will be set per transaction
            )
            print("微信支付客户端初始化成功")
        except Exception as e:
            print(f"微信支付客户端初始化失败：{str(e)}")

    def create_payment(self, user_id: str, plan_type: str, amount: float,
                      payment_method: str = "alipay") -> Dict[str, Any]:
        """Create a payment order"""
        try:
            # Validate plan
            if plan_type not in Config.SUBSCRIPTION_PLANS:
                raise ValueError("无效的订阅计划")

            plan = Config.SUBSCRIPTION_PLANS[plan_type]

            # Create order
            order_id = f"ORDER_{int(time.time())}_{str(uuid.uuid4())[:8]}"

            order_data = {
                "order_id": order_id,
                "user_id": user_id,
                "plan_type": plan_type,
                "amount": amount,
                "payment_method": payment_method,
                "status": "pending",
                "created_at": datetime.now().isoformat()
            }

            # Save order to database (simplified - you'd want a proper orders table)
            self._save_order(order_data)

            # Create payment based on method
            if payment_method == "alipay":
                return self._create_alipay_payment(order_data)
            elif payment_method == "wechat":
                return self._create_wechat_payment(order_data)
            else:
                raise ValueError("不支持的支付方式")

        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    def _create_alipay_payment(self, order_data: Dict) -> Dict[str, Any]:
        """Create Alipay payment"""
        if not self.alipay_client:
            return {
                "success": False,
                "error": "支付宝支付未配置"
            }

        try:
            # Prepare order data
            order_string = self.alipay_client.api_alipay_trade_page_pay(
                out_trade_no=order_data["order_id"],
                total_amount=str(order_data["amount"]),
                subject=f"{Config.APP_NAME_CN} - {Config.SUBSCRIPTION_PLANS[order_data['plan_type']]['name']}",
                return_url="http://localhost:8501/payment/return",  # Your return URL
                notify_url="http://localhost:8501/payment/notify"   # Your notify URL
            )

            # Generate payment URL
            payment_url = "https://openapi.alipay.com/gateway.do?" + order_string

            return {
                "success": True,
                "payment_url": payment_url,
                "order_id": order_data["order_id"],
                "qr_code": None,  # Could generate QR code for mobile
                "method": "alipay"
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"创建支付宝支付失败：{str(e)}"
            }

    def _create_wechat_payment(self, order_data: Dict) -> Dict[str, Any]:
        """Create WeChat payment"""
        if not self.wechat_client:
            return {
                "success": False,
                "error": "微信支付未配置"
            }

        try:
            # Prepare payment request
            payment_data = {
                "out_trade_no": order_data["order_id"],
                "description": f"{Config.APP_NAME_CN} - {Config.SUBSCRIPTION_PLANS[order_data['plan_type']]['name']}",
                "amount": {
                    "total": int(order_data["amount"] * 100),  # WeChat uses cents
                    "currency": "CNY"
                },
                "notify_url": "http://localhost:8501/payment/wechat/notify"
            }

            # Create payment
            response = self.wechat_client.pay(
                description=payment_data["description"],
                out_trade_no=payment_data["out_trade_no"],
                amount=payment_data["amount"],
                notify_url=payment_data["notify_url"]
            )

            return {
                "success": True,
                "qr_code": response.get("code_url"),  # QR code for scanning
                "order_id": order_data["order_id"],
                "payment_url": None,
                "method": "wechat"
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"创建微信支付失败：{str(e)}"
            }

    def verify_payment(self, payment_data: Dict, payment_method: str) -> bool:
        """Verify payment callback"""
        try:
            if payment_method == "alipay":
                return self._verify_alipay_payment(payment_data)
            elif payment_method == "wechat":
                return self._verify_wechat_payment(payment_data)
            else:
                return False

        except Exception as e:
            print(f"支付验证失败：{str(e)}")
            return False

    def _verify_alipay_payment(self, payment_data: Dict) -> bool:
        """Verify Alipay payment"""
        if not self.alipay_client:
            return False

        try:
            # Verify signature
            sign = payment_data.pop("sign")
            verified = self.alipay_client.verify(payment_data, sign)

            if verified and payment_data.get("trade_status") == "TRADE_SUCCESS":
                order_id = payment_data.get("out_trade_no")
                return self._process_successful_payment(order_id, payment_data)

            return False

        except Exception as e:
            print(f"支付宝支付验证失败：{str(e)}")
            return False

    def _verify_wechat_payment(self, payment_data: Dict) -> bool:
        """Verify WeChat payment"""
        if not self.wechat_client:
            return False

        try:
            # Verify payment notification
            # This is a simplified implementation
            # In production, you'd verify the signature and decrypt the data

            if payment_data.get("trade_state") == "SUCCESS":
                order_id = payment_data.get("out_trade_no")
                return self._process_successful_payment(order_id, payment_data)

            return False

        except Exception as e:
            print(f"微信支付验证失败：{str(e)}")
            return False

    def _process_successful_payment(self, order_id: str, payment_data: Dict) -> bool:
        """Process successful payment"""
        try:
            # Get order data
            order = self._get_order(order_id)
            if not order:
                return False

            # Update user subscription
            user_id = order["user_id"]
            plan_type = order["plan_type"]
            plan = Config.SUBSCRIPTION_PLANS[plan_type]

            # Calculate new expiration date
            current_expires = self._get_current_expiration(user_id)
            if current_expires and current_expires > datetime.now():
                # Extend existing subscription
                new_expires = current_expires + timedelta(days=plan["duration_days"])
            else:
                # New subscription
                new_expires = datetime.now() + timedelta(days=plan["duration_days"])

            # Update database
            self.db.update_subscription(user_id, plan_type, new_expires)

            # Update order status
            self._update_order_status(order_id, "completed", payment_data)

            print(f"订阅更新成功：用户{user_id}，计划{plan_type}，到期时间{new_expires}")
            return True

        except Exception as e:
            print(f"处理成功支付失败：{str(e)}")
            return False

    def get_payment_status(self, order_id: str) -> Dict[str, Any]:
        """Get payment status"""
        try:
            order = self._get_order(order_id)
            if not order:
                return {"status": "not_found"}

            return {
                "status": order["status"],
                "order_id": order_id,
                "amount": order["amount"],
                "plan_type": order["plan_type"],
                "created_at": order["created_at"]
            }

        except Exception as e:
            return {
                "status": "error",
                "error": str(e)
            }

    def cancel_payment(self, order_id: str) -> bool:
        """Cancel payment order"""
        try:
            return self._update_order_status(order_id, "cancelled")
        except Exception as e:
            print(f"取消支付失败：{str(e)}")
            return False

    def get_subscription_info(self, user_id: str) -> Dict[str, Any]:
        """Get user subscription information"""
        try:
            # Get user info from database
            import sqlite3
            with sqlite3.connect(self.db.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT subscription_type, subscription_expires_at
                    FROM users WHERE id = ?
                ''', (user_id,))

                result = cursor.fetchone()
                if result:
                    subscription_type = result[0]
                    expires_at_str = result[1]

                    if expires_at_str:
                        expires_at = datetime.fromisoformat(expires_at_str)
                        is_active = expires_at > datetime.now()
                        days_left = (expires_at - datetime.now()).days if is_active else 0
                    else:
                        expires_at = None
                        is_active = False
                        days_left = 0

                    return {
                        "subscription_type": subscription_type,
                        "is_active": is_active,
                        "expires_at": expires_at.isoformat() if expires_at else None,
                        "days_left": days_left,
                        "plan_name": Config.SUBSCRIPTION_PLANS.get(subscription_type, {}).get("name", "未知计划")
                    }

            return {"subscription_type": "none", "is_active": False}

        except Exception as e:
            print(f"获取订阅信息失败：{str(e)}")
            return {"subscription_type": "none", "is_active": False, "error": str(e)}

    def _save_order(self, order_data: Dict):
        """Save order to database (simplified implementation)"""
        # In production, you'd have a proper orders table
        # For now, store in a simple way
        pass

    def _get_order(self, order_id: str) -> Optional[Dict]:
        """Get order from database"""
        # Simplified implementation
        # In production, query from orders table
        return {
            "order_id": order_id,
            "user_id": "sample_user",
            "plan_type": "monthly",
            "amount": 26.6,
            "status": "pending",
            "created_at": datetime.now().isoformat()
        }

    def _update_order_status(self, order_id: str, status: str, payment_data: Dict = None) -> bool:
        """Update order status"""
        # Simplified implementation
        return True

    def _get_current_expiration(self, user_id: str) -> Optional[datetime]:
        """Get current subscription expiration"""
        try:
            import sqlite3
            with sqlite3.connect(self.db.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT subscription_expires_at FROM users WHERE id = ?
                ''', (user_id,))

                result = cursor.fetchone()
                if result and result[0]:
                    return datetime.fromisoformat(result[0])

            return None

        except Exception as e:
            print(f"获取当前过期时间失败：{str(e)}")
            return None

    def generate_payment_qr(self, payment_url: str) -> str:
        """Generate QR code for payment (returns base64 encoded image)"""
        try:
            import qrcode
            from io import BytesIO
            import base64

            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(payment_url)
            qr.make(fit=True)

            img = qr.make_image(fill_color="black", back_color="white")

            # Convert to base64
            buffered = BytesIO()
            img.save(buffered, format="PNG")
            img_str = base64.b64encode(buffered.getvalue()).decode()

            return f"data:image/png;base64,{img_str}"

        except ImportError:
            return ""  # QR code library not available
        except Exception as e:
            print(f"生成二维码失败：{str(e)}")
            return ""

    def get_pricing_info(self) -> Dict[str, Any]:
        """Get pricing information for display"""
        return {
            "plans": Config.SUBSCRIPTION_PLANS,
            "currency": "CNY",
            "trial_days": Config.FREE_TRIAL_DAYS,
            "trial_limits": {
                "conversations": Config.FREE_TRIAL_CONVERSATIONS,
                "file_uploads": Config.FREE_TRIAL_FILE_UPLOADS
            }
        }

    def process_refund(self, order_id: str, reason: str = "") -> Dict[str, Any]:
        """Process refund (simplified implementation)"""
        try:
            order = self._get_order(order_id)
            if not order:
                return {"success": False, "error": "订单不存在"}

            # In production, call payment provider's refund API
            # For now, just mark as refunded

            self._update_order_status(order_id, "refunded")

            return {
                "success": True,
                "refund_id": f"REFUND_{int(time.time())}",
                "amount": order["amount"],
                "message": "退款处理中，请等待到账"
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"退款处理失败：{str(e)}"
            }

    def health_check(self) -> Dict[str, Any]:
        """Check payment system health"""
        status = {
            "alipay": {
                "configured": self.alipay_client is not None,
                "status": "healthy" if self.alipay_client else "not_configured"
            },
            "wechat": {
                "configured": self.wechat_client is not None,
                "status": "healthy" if self.wechat_client else "not_configured"
            }
        }

        overall_status = "healthy" if (status["alipay"]["configured"] or status["wechat"]["configured"]) else "no_payment_methods"

        return {
            "overall_status": overall_status,
            "payment_methods": status,
            "timestamp": datetime.now().isoformat()
        }