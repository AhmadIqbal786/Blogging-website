from ..backend.app import Blog

class MonetizationEngine:
    def __init__(self, db_session):
        self.db_session = db_session

    def calculate_ad_earnings(self, blog_views, rpm=2.5):
        # rpm = revenue per thousand impressions
        return (blog_views / 1000.0) * rpm

    def calculate_affiliate_earnings(self, clicks, conversion_rate=0.03, average_order=65, commission_rate=0.15):
        conversions = clicks * conversion_rate
        return conversions * average_order * commission_rate

    def calculate_total_earnings(self, user_id):
        user_blogs = self.db_session.query(Blog).filter_by(user_id=user_id).all()
        total_views = sum(b.views for b in user_blogs)
        ad = self.calculate_ad_earnings(total_views)
        # Placeholder: more sources can be added
        return round(ad, 2)