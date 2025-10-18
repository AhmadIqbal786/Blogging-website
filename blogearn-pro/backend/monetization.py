from datetime import datetime
import uuid
from .models import Earning, Blog

class MonetizationEngine:
    def __init__(self):
        self.income_sources = {
            'ads': self.calculate_ad_earnings,
            'affiliate': self.calculate_affiliate_earnings,
            'sponsored': self.calculate_sponsored_earnings,
            'donations': self.calculate_donation_earnings
        }
    
    def calculate_ad_earnings(self, blog_views):
        """Calculate earnings from ad views"""
        rpm = 2.5  # $2.50 RPM (Revenue Per Thousand impressions)
        return (blog_views / 1000) * rpm
    
    def calculate_affiliate_earnings(self, clicks, conversion_rate=0.03, average_order=65):
        """Calculate earnings from affiliate marketing"""
        commission_rate = 0.15  # 15% commission
        conversions = clicks * conversion_rate
        return conversions * average_order * commission_rate
    
    def calculate_sponsored_earnings(self, post_reach):
        """Calculate earnings from sponsored content"""
        base_rate = 50  # Base rate for sponsored posts
        reach_multiplier = post_reach / 1000
        return base_rate * reach_multiplier
    
    def calculate_donation_earnings(self, amount):
        """Process donation earnings"""
        platform_fee = 0.05  # 5% platform fee
        return amount * (1 - platform_fee)
    
    def process_view_earning(self, blog):
        """Process earnings from a blog view"""
        earning_amount = 0.01  # $0.01 per view
        
        earning = Earning(
            user_id=blog.user_id,
            source='blog_view',
            amount=earning_amount,
            description=f'View earning from blog: {blog.title}',
            transaction_id=str(uuid.uuid4()),
            status='completed'
        )
        
        return earning
    
    def process_affiliate_click(self, user_id, product_id):
        """Process an affiliate link click"""
        earning = Earning(
            user_id=user_id,
            source='affiliate_click',
            amount=0.0,  # Amount will be updated when purchase is confirmed
            description=f'Affiliate click for product {product_id}',
            transaction_id=str(uuid.uuid4()),
            status='pending'
        )
        
        return earning
    
    def calculate_total_earnings(self, user_id):
        """Calculate total earnings for a user"""
        from . import db
        
        total = db.session.query(db.func.sum(Earning.amount))\
            .filter_by(user_id=user_id, status='completed')\
            .scalar() or 0.0
        
        return round(total, 2)
    
    def get_earnings_by_source(self, user_id):
        """Get earnings breakdown by source"""
        from . import db
        
        earnings = db.session.query(
            Earning.source,
            db.func.sum(Earning.amount).label('total')
        ).filter_by(
            user_id=user_id,
            status='completed'
        ).group_by(Earning.source).all()
        
        return {source: float(total) for source, total in earnings}
    
    def can_withdraw(self, user_id, minimum_amount=50):
        """Check if user can withdraw their earnings"""
        total_earnings = self.calculate_total_earnings(user_id)
        return total_earnings >= minimum_amount