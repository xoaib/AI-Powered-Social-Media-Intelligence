"""
Text Generator - Module for generating text content using OpenAI's GPT models.

Handles creating prompts, calling the OpenAI API, and processing responses
for different content types and platforms.
"""

import logging
import os
import json
import openai
from typing import Dict, List, Any, Optional, Union
import time

from .brand_guidelines import BrandGuidelinesManager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("TextGenerator")

class TextGenerator:
    """
    Generates text content using OpenAI's GPT models.
    Incorporates brand guidelines and platform-specific requirements.
    """
    
    def __init__(
        self, 
        brand_manager: BrandGuidelinesManager = None, # Make optional for cleaner initialization
        api_key: str = None, # Allow passing API key directly
        model: str = "gpt-4",
        temperature: float = 0.7,
        max_retries: int = 3
    ):
        """
        Initialize the TextGenerator.
        """
        self.brand_manager = brand_manager
        self.model = model
        self.temperature = temperature
        self.max_retries = max_retries
        
        # Load API key
        openai.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        if not openai.api_key:
            logger.warning("OpenAI API key not found. Text generation will fail.")
        
        logger.info("TextGenerator initialized with model: %s", model)
    
    def generate_text(
        self, 
        context: Dict[str, Any], # Changed from prompt: str to context: Dict for better structure
        platform: str = None,
        max_length: int = 1000,
        temperature: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Generate text content using the OpenAI API.
        
        Args:
            context: Dictionary containing full context (trend, platform, guidelines)
            platform: Target platform
            
        Returns:
            Dict containing generated text/caption features.
        """
        if not openai.api_key:
            raise ValueError("OpenAI API key not configured")
        
        # Construct the specialized prompt
        prompt = self._construct_prompt(context, platform)
        
        retries = 0
        while retries <= self.max_retries:
            try:
                logger.info(f"Initiating Strategy Synthesis for {platform}...")
                
                response = openai.ChatCompletion.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": self._get_system_message()},
                        {"role": "user", "content": prompt}
                    ],
                    max_tokens=max_length,
                    temperature=temperature or self.temperature,
                    n=1
                )
                
                # Parse the output - we expect JSON if possible or structured text
                # For this refactor, we stick to text but ensure high quality
                generated_text = response.choices[0].message.content.strip()
                
                logger.info("Content synthesized successfully.")
                
                # Basic wrapping to match expected Dict return
                if platform == "instagram":
                    return {"caption": generated_text}
                else:
                    return {"text": generated_text}
                
            except Exception as e:
                logger.error(f"Synthesis Error: {e}")
                retries += 1
                time.sleep(2 ** retries)
                if retries > self.max_retries:
                    raise
        
        return {"error": "Max retries exceeded"}
    
    def _get_system_message(self) -> str:
        """
        Create a system message that includes brand guidelines.
        
        Updated Persona: Senior Digital Marketing Strategist.
        """
        system_message = (
            "You are a Senior Digital Marketing Strategist for a scientific organization. "
            "Your role is to analyze social trends and synthesize them into "
            "high-value, brand-aligned communication assets.\n\n"
            "CORE DIRECTIVES:\n"
            "1. PRIORITIZE VALUE: Every post must offer educational value, insight, or inspiration. No fluff.\n"
            "2. MAINTAIN AUTHORITY: Use a tone that is knowledgeable yet accessible. Avoid teen slang unless clearly satirical.\n"
            "3. STRATEGIC RELEVANCE: Connect the trend to the brand's core mission (science education/astronomy) naturally.\n"
            "4. PLATFORM NATIVE: Adapt structure perfectly to the target platform (e.g., succinct for Twitter, visual-storytelling for IG)."
        )
        
        if self.brand_manager and self.brand_manager.guidelines:
            brand_voice = self.brand_manager.get_brand_voice()
            if brand_voice:
                system_message += f"\n\nBRAND VOICE PROTOCOL: {brand_voice}"
            
        return system_message
        
    def _construct_prompt(self, context: Dict[str, Any], platform: str) -> str:
        """Helper to build the specific user prompt from context."""
        trend = context.get('trend', {})
        trend_title = trend.get('title') or trend.get('name', 'Unknown')
        
        prompt = (
            f"OBJECTIVE: Create a {platform.upper()} post leveraging the following intelligence.\n\n"
            f"TREND SIGNAL: {trend_title}\n"
            f"CONTEXT/DATA: {json.dumps(trend, default=str)}\n\n"
            f"ACTION: Draft the content. Include hooks and call-to-action."
        )
        return prompt

    def generate_image_prompt(self, trend: Dict[str, Any], platform: str, brand_guidelines: Dict[str, Any]) -> str:
        """Generates a technical prompt for the image generator."""
        # Simple implementation for now
        trend_title = trend.get('title', 'space')
        return f"cinematic shot of {trend_title}, confident, scientific, 8k resolution, {platform} style"

    def moderate_content(self, content: str) -> bool:
        """Check content safety."""
        # Simplified placeholder
        return True 