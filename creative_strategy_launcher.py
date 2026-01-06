#! /usr/bin/env python
"""
Launcher for Creative Strategy Unit.

Executes a strategy cycle: analyzing intelligence and generating assets.
"""

import os
import sys
import json
import argparse
import logging
from dotenv import load_dotenv

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agents.trend_scanner.market_intelligence import MarketIntelligenceAgent
from agents.content_creator.creative_strategy import CreativeStrategyAgent

logging.basicConfig(level=logging.INFO, format='%(asctime)s - [Strategy_CLI] - %(levelname)s - %(message)s')
logger = logging.getLogger("Strategy_CLI")

def main():
    parser = argparse.ArgumentParser(description="Gravity Creative Strategy")
    parser.add_argument("--brand", default="agents/content_creator/example_brand_guidelines.json")
    args = parser.parse_args()
    
    load_dotenv()
    
    # 1. Gather Intelligence
    logger.info("Acquiring Target Intelligence...")
    intel_agent = MarketIntelligenceAgent()
    brief = intel_agent.scan_trends() # Returns detailed dict
    
    # 2. Execute Strategy
    logger.info("Engaging Strategic Synthesis...")
    strategist = CreativeStrategyAgent(brand_guidelines_path=args.brand)
    
    reports = strategist.generate_campaign_assets(
        trend_data={"title": "General Domain Scan", "confidence_score": 0.9, "hashtags": []}, # Simplified for CLI demo
        platforms=["twitter", "linkedin"]
    )
    
    # 3. Report
    print("\n" + "="*60)
    print("GRAVITY STRATEGY OUTPUT")
    print("="*60)
    for platform, content in reports.items():
        print(f"\n[CHANNEL: {platform.upper()}]")
        print(json.dumps(content, indent=2))
        
    logger.info("Strategy Cycle Complete.")

if __name__ == "__main__":
    main() 