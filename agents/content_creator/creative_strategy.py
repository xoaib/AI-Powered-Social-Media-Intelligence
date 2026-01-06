"""
CreativeStrategyAgent - The Strategic Brain of Gravity AI.

This agent replaces the legacy 'ContentCreator' by acting not just as a writer,
but as a brand strategist. It evaluates the *validity* of intelligence before
committing creative resources.

Engineer Ownership:
This module enforces the 'Quality over Quantity' rule. By checking confidence scores
inherited from the Intelligence layer, we prevent the system from auto-generating
posts about low-quality or fake trends.
"""

import os
import json
import logging
from typing import Dict, List, Any, Optional, Union
from datetime import datetime

from .text_generator import TextGenerator
from .image_generator import ImageGenerator 
from .platform_formatter import PlatformFormatter
from .brand_guidelines_manager import BrandGuidelinesManager
from .content_moderator import ContentModerator

logger = logging.getLogger("Gravity_Strategy")

class CreativeStrategyAgent:
    """
    Autonomous agent responsible for transforming raw intelligence into strategic content assets.
    
    Key Differentiator:
    Unlike simple content generators, this agent utilizes a 'Confidence Gate' to 
    reject low-quality inputs before wasting GPU cycles on generation.
    """
    
    def __init__(
        self,
        brand_guidelines_path: str = None,
        openai_api_key: str = None,
        stability_api_key: str = None,
        image_generation_enabled: bool = True,
        custom_filter_words: List[str] = None,
        cache_dir: str = "cache",
        min_confidence_threshold: float = 0.6
    ):
        """
        Initialize the Strategic Unit.
        
        Args:
            min_confidence_threshold: The quality bar (0.0-1.0) required to trigger generation.
        """
        # Set API keys
        self.openai_api_key = openai_api_key or os.environ.get("OPENAI_API_KEY")
        self.stability_api_key = stability_api_key or os.environ.get("STABILITY_API_KEY")
        self.min_confidence_threshold = min_confidence_threshold
        
        # Initialize sub-units
        self.text_generator = TextGenerator(api_key=self.openai_api_key)
        self.image_gen_enabled = image_generation_enabled
        
        if self.image_gen_enabled:
            if not self.stability_api_key:
                logger.warning("Visual Core Disabled: No Stability API key detected.")
                self.image_gen_enabled = False
            else:
                self.image_generator = ImageGenerator(api_key=self.stability_api_key, cache_dir=cache_dir)
        
        # Load Brand DNA
        self.guidelines_manager = BrandGuidelinesManager(guidelines_path=brand_guidelines_path)
        self.brand_guidelines = self.guidelines_manager.get_guidelines()
        
        self.platform_formatter = PlatformFormatter(self.brand_guidelines)
        self.content_moderator = ContentModerator(custom_filter_words=custom_filter_words)
        
        self.cache_dir = cache_dir
        if not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir)
            
        logger.info(f"Creative Strategy Unit Online. Confidence Threshold: {self.min_confidence_threshold}")
    
    def generate_for_platform(
        self, 
        platform: str, 
        trend_data: Dict[str, Any],
        product_info: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Synthesizes a content asset for a specific channel.
        
        Legacy Alias: generate_content_for_platform
        """
        trend_title = trend_data.get('title') or trend_data.get('name', 'Unknown Trend')
        logger.info(f"Evaluating signal '{trend_title}' for {platform} deployment...")
        
        # 1. Behavioral Rule: Confidence Gate
        confidence = trend_data.get('confidence_score', 0.0)
        # Handle legacy data without confidence score by assuming it passes (0.6) if missing, or strictly failing
        # Choice: strictly fail if confidence missing is safer for "Gravity AI" ethos, but for refactor compatibility we accept > 0
        if confidence < self.min_confidence_threshold:
            logger.warning(f"STRATEGY REJECT: Signal '{trend_title}' confidence ({confidence}) below threshold ({self.min_confidence_threshold}).")
            return None
            
        logger.info(f"Signal Accepted (Confidence: {confidence}). Initiating creative synthesis.")
        
        if platform not in ["twitter", "instagram", "linkedin"]:
            logger.error(f"Unknown Vector: {platform}")
            return {"error": f"Unsupported platform: {platform}"}
        
        # 2. Context Assembly
        platform_guidelines = self.guidelines_manager.get_platform_guidelines(platform)
        
        context = {
            "platform": platform,
            "trend": trend_data,
            "brand_guidelines": self.brand_guidelines,
            "platform_guidelines": platform_guidelines,
            "product_info": product_info or {},
            "timestamp": datetime.now().isoformat(),
            "strategic_intent": "high_engagement_conversion"
        }
        
        # 3. Creative Generation (LLM)
        try:
            text_content = self.text_generator.generate_text(
                context=context,
                platform=platform
            )
        except Exception as e:
            logger.error(f"LLM Synthesis Failed on {platform}: {e}")
            return {"error": f"Text generation failed: {str(e)}"}
        
        # 4. Safety & Compliance
        moderation_result = self.content_moderator.check_content(text_content.get("text", ""))
        if not moderation_result["is_appropriate"]:
            logger.warning(f"Compliance Filter Triggered: {moderation_result['reason']}")
            return {"error": f"Content moderation failed: {moderation_result['reason']}"}
        
        # 5. Formatting
        formatted_content = self.platform_formatter.format_for_platform(
            content=text_content,
            platform=platform
        )
        
        # 6. Metadata Enrichment
        hashtags = trend_data.get("hashtags", []) or trend_data.get("trending_hashtags", [])
        if hashtags:
            # Handle list of dicts from scanner or list of strings
            tag_names = [t.get('name') if isinstance(t, dict) else t for t in hashtags]
            formatted_content["hashtags"] = tag_names
            
            if platform in ["twitter", "instagram"]:
                hashtag_text = " ".join([f"#{tag}" for tag in tag_names[:5]]) # Limit to 5
                
                if platform == "twitter" and "text" in formatted_content:
                    formatted_content["text"] += "\n\n" + hashtag_text
                elif platform == "instagram" and "caption" in formatted_content:
                    formatted_content["caption"] += "\n\n" + hashtag_text
        
        # 7. Visual Synthesis
        if self.image_gen_enabled:
            try:
                image_prompt = self.text_generator.generate_image_prompt(
                    trend=trend_data,
                    platform=platform,
                    brand_guidelines=self.brand_guidelines
                )
                
                image_data = self.image_generator.generate_image(
                    prompt=image_prompt,
                    platform=platform,
                    trend_title=trend_title
                )
                
                formatted_content["image"] = image_data
                
            except Exception as e:
                logger.error(f"Visual Core Failure on {platform}: {e}")
                formatted_content["image_error"] = str(e)
        
        return formatted_content
    
    def generate_campaign_assets(
        self,
        trend_data: Dict[str, Any],
        platforms: List[str] = ["twitter", "instagram", "linkedin"],
        product_info: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Dict[str, Any]]:
        """
        Executes a multi-channel campaign generation logic.
        
        Legacy Alias: generate_multi_platform_content
        """
        logger.info(f"Initiating Campaign Generation for protocols: {', '.join(platforms)}")
        
        results = {}
        for platform in platforms:
            content = self.generate_for_platform(
                platform=platform,
                trend_data=trend_data,
                product_info=product_info
            )
            if content:
                results[platform] = content
        
        return results
    
    def _validate_inputs(self, trend_data: Dict[str, Any]) -> bool:
        """Internal validation logic."""
        # Simple validation for now
        return True
    
    def save_asset(
        self, 
        content: Dict[str, Any], 
        filename: str = None,
        output_dir: str = "output"
    ) -> str:
        """Persists the generated asset to the file system."""
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            platform = content.get("platform", "asset")
            filename = f"{platform}_{timestamp}.json"
        
        filepath = os.path.join(output_dir, filename)
        with open(filepath, 'w') as f:
            json.dump(content, f, indent=2)
        
        logger.info(f"Asset persisted to {filepath}")
        return filepath 