"""
MarketIntelligenceAgent - The Eyes and Ears of Gravity AI.

This agent is responsible for the 'Intelligence' phase of the pipeline.
It ingests raw signals from multiple social vectors, normalizes them, and
computes a 'Confidence Score' to separate signal from noise.

Engineer Ownership:
This module prioritizes *validity* over *volume*. We deliberately discard
low-confidence trends to prevent the Strategy Agent from hallucinating
on weak signals.
"""

import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import statistics

from .twitter_scanner import TwitterScanner
from .instagram_scanner import InstagramScanner
from .linkedin_scanner import LinkedInScanner
from .cache_manager import CacheManager

# Configure formatted logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [MarketIntelligence] - %(levelname)s - %(message)s'
)
logger = logging.getLogger("Gravity_Intelligence")

class MarketIntelligenceAgent:
    """
    Primary intelligence gatherer for the Gravity AI ecosystem.
    
    Architecture Note:
    We use a Facade pattern here to aggregate diverse API responses (Twitter, LinkedIn, IG)
    into a unified 'Signal' object that the Strategy Agent can consume without 
    knowing the source formatting.
    """
    
    def __init__(
        self, 
        cache_duration: int = 3600,
        relevant_topics: List[str] = None
    ):
        """
        Initialize the Market Intelligence Unit.
        
        Args:
            cache_duration: Time to trust intelligence before refreshing (seconds).
            relevant_topics: Semantic domain boundaries for the agent.
        """
        self.cache_manager = CacheManager()
        self.cache_duration = cache_duration
        
        # Domain configuration
        self.relevant_topics = relevant_topics or [
            "astronomy", "space", "physics", "education", "science", 
            "telescope", "nasa", "spacex", "astrophotography", "cosmos"
        ]
        
        # Initialize sub-scanners
        self.twitter_scanner = TwitterScanner(self.relevant_topics)
        self.instagram_scanner = InstagramScanner(self.relevant_topics)
        self.linkedin_scanner = LinkedInScanner(self.relevant_topics)
        
        logger.info(f"Intelligence Unit Online. Monitoring {len(self.relevant_topics)} semantic vectors.")

    def scan_trends(self, keywords: List[str] = None) -> Dict[str, Any]:
        """
        Executes a full cross-platform intelligence sweep.
        
        Legacy Alias: scan_all_platforms
        
        Returns:
            Dict containing normalized, scored trend data.
        """
        if keywords:
            self.relevant_topics = keywords
            # Re-initialize scanners with new topics if needed
            self.twitter_scanner.relevant_topics = [t.lower() for t in keywords]
            self.linkedin_scanner.relevant_topics = [t.lower() for t in keywords]
            # Instagram scanner needs re-init to regen hashtags
            self.instagram_scanner = InstagramScanner(keywords)

        # Cache Look-aside Pattern
        cached_data = self.cache_manager.get_cached_trends()
        if cached_data and not self._is_cache_expired(cached_data.get('timestamp')):
            logger.info(f"Cache Hit. Using intelligence from {cached_data.get('timestamp')}.")
            return cached_data.get('data')
        
        logger.info("Cache Miss. Initiating active network scan...")
        
        # Parallel scanning could be implemented here for performance
        raw_intelligence = {
            "timestamp": datetime.now().isoformat(),
            "twitter": self._scan_twitter(),
            "instagram": self._scan_instagram(),
            "linkedin": self._scan_linkedin()
        }
        
        # Processing & Scoring
        processed_intelligence = self._process_and_score_intelligence(raw_intelligence)
        
        # Write-through Cache
        self.cache_manager.cache_trends(processed_intelligence)
        
        return processed_intelligence

    def _process_and_score_intelligence(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        The core value-add: Normalizing and Scoring raw data.
        """
        scored_data = raw_data.copy()
        
        # Add Confidence Scores to Twitter Trends
        if "trending_hashtags" in scored_data.get("twitter", {}):
            for trend in scored_data["twitter"]["trending_hashtags"]:
                trend["confidence_score"] = self.calculate_confidence_score(
                    source="twitter",
                    metrics={"volume": trend.get("tweet_volume", 0), "relevance": trend.get("relevance_score", 0)}
                )
        
        # Add Confidence Scores to Instagram Trends
        if "trending_hashtags" in scored_data.get("instagram", {}):
            for trend in scored_data["instagram"]["trending_hashtags"]:
                trend["confidence_score"] = self.calculate_confidence_score(
                    source="instagram",
                    metrics={"engagement": trend.get("engagement_score", 0), "posts": trend.get("post_count", 0)}
                )

        # Add Confidence Scores to LinkedIn Trends
        if "trending_topics" in scored_data.get("linkedin", {}):
            for trend in scored_data["linkedin"]["trending_topics"]:
                trend["confidence_score"] = self.calculate_confidence_score(
                    source="linkedin",
                    metrics={"relevance": trend.get("relevance_score", 0)}
                )
                
        return scored_data

    def calculate_confidence_score(self, source: str, metrics: Dict[str, float]) -> float:
        """
        Calculates a centralized Confidence Score (0.0 - 1.0).
        
        Design Decision:
        We use varying weights per platform because 'volume' on Twitter means 
        something different than 'engagement' on LinkedIn.
        """
        score = 0.5  # Base certainty
        
        try:
            if source == "twitter":
                # Volume is the strongest signal on Twitter
                vol = metrics.get("volume", 0)
                rel = metrics.get("relevance", 0)
                
                # Normalize volume (logarithmic scale would be better, using linear clamp for MVP)
                vol_score = min(vol / 10000, 1.0) if vol else 0.5
                
                score = (vol_score * 0.4) + (rel * 0.6)
                
            elif source == "instagram":
                # Engagement is king on IG
                eng = metrics.get("engagement", 0)
                # Heuristic normalization
                eng_score = min(eng / 100, 1.0)
                score = eng_score
                
            elif source == "linkedin":
                # Relevance to domain is the only signal we trust on LI
                score = metrics.get("relevance", 0)
                
        except Exception as e:
            logger.warning(f"Scoring algorithm failure: {e}. Defaulting to base confidence.")
            
        return round(score, 2)

    def _scan_twitter(self) -> Dict[str, Any]:
        """Wrapper for Twitter intelligence gathering."""
        logger.info("Scanning Vector: [TWITTER]")
        try:
            return self.twitter_scanner.get_trending_topics()
        except Exception as e:
            logger.error(f"Vector Scan Failed [TWITTER]: {e}")
            return {"error": str(e), "trending_hashtags": []}

    def _scan_instagram(self) -> Dict[str, Any]:
        """Wrapper for Instagram intelligence gathering."""
        logger.info("Scanning Vector: [INSTAGRAM]")
        try:
            return self.instagram_scanner.get_trending_hashtags()
        except Exception as e:
            logger.error(f"Vector Scan Failed [INSTAGRAM]: {e}")
            return {"error": str(e), "trending_hashtags": []}

    def _scan_linkedin(self) -> Dict[str, Any]:
        """Wrapper for LinkedIn intelligence gathering."""
        logger.info("Scanning Vector: [LINKEDIN]")
        try:
            return self.linkedin_scanner.get_trending_topics()
        except Exception as e:
            logger.error(f"Vector Scan Failed [LINKEDIN]: {e}")
            return {"error": str(e), "trending_topics": []}

    def _is_cache_expired(self, timestamp: Any) -> bool:
        if not timestamp:
            return True
        # Handle string timestamp if loaded from JSON
        if isinstance(timestamp, str):
            timestamp = datetime.fromisoformat(timestamp)
            
        expiry_time = timestamp + timedelta(seconds=self.cache_duration)
        return datetime.now() > expiry_time

    def generate_intelligence_brief(self) -> str:
        """
        Generates a human-readable Intelligence Briefing.
        
        Replaces: generate_trend_report
        """
        trends = self.scan_trends()
        
        report = []
        report.append(f"# GRAVITY AI INTELLIGENCE BRIEF // {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        report.append("---")
        
        # Twitter Section
        tw_data = trends.get("twitter", {})
        if "error" not in tw_data:
            hashtags = tw_data.get("trending_hashtags", [])
            high_conf_tags = [T for T in hashtags if T.get("confidence_score", 0) > 0.6]
            
            report.append(f"## TWITTER SECTOR")
            if high_conf_tags:
                report.append(f"**High Confidence Signals ({len(high_conf_tags)}):**")
                for tag in high_conf_tags[:3]:
                    report.append(f"- `#{tag['name']}` (Confidence: {int(tag.get('confidence_score',0)*100)}%)")
            else:
                report.append("No high-confidence signals detected.")
        
        # LinkedIn Section
        li_data = trends.get("linkedin", {})
        if "error" not in li_data:
            topics = li_data.get("trending_topics", [])
            high_rel_topics = [T for T in topics if T.get("relevance_score", 0) > 0.7]
            
            report.append(f"\n## LINKEDIN SECTOR")
            if high_rel_topics:
                report.append(f"**Strategic Alignment:**")
                for topic in high_rel_topics[:3]:
                    report.append(f"- {topic['name']} (Relevance: {int(topic.get('relevance_score',0)*100)}%)")
        
        report.append("\n**ENGINEER NOTE**: This briefing filters noise (<60% confidence). Raw data available in JSON logs.")
        
        return "\n".join(report)

if __name__ == "__main__":
    # Unit Test
    agent = MarketIntelligenceAgent()
    print(agent.generate_intelligence_brief()) 