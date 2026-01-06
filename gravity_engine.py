#! /usr/bin/env python3
"""
GravityEngine - The Core Orchestrator for Gravity AI Social Intelligence

This engine manages the lifecycle of autonomous agents, ensuring a clean separation
of concerns between Market Intelligence, Creative Strategy, and Distribution.
"""

import os
import sys
import json
import logging
import argparse
import time
import threading
import schedule
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

# Add the project root to the Python path
sys.path.insert(0, str(Path(__file__).resolve().parent))

# Import Gravity Agents
from agents.trend_scanner.market_intelligence import MarketIntelligenceAgent
from agents.content_creator.creative_strategy import CreativeStrategyAgent
from agents.scheduler.distribution_agent import DistributionAgent
from agents.scheduler.post_scheduler import PostScheduler

# Configure logging with proper structural context
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [GravityEngine] - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('gravity_engine.log')
    ]
)

logger = logging.getLogger("gravity_core")

class DateTimeEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)


class GravityEngine:
    """
    The central nervous system of Gravity AI.
    
    Responsible for:
    1. trigger_intelligence_cycle(): Spawning the Market Intelligence Agent.
    2. trigger_strategy_cycle(): Handing off insights to the Creative Strategy Agent.
    3. trigger_distribution_cycle(): Managing the final output via the Distribution Agent.

    Engineer Note:
    We chose a monolithic orchestrator here rather than event-bus to keep the 
    control flow immediate and debuggable for this stage of the project.
    """
    
    def __init__(
        self,
        data_dir: str = "data",
        cache_dir: str = "cache",
        content_dir: str = "content",
        logs_dir: str = "logs",
        brand_file: str = "agents/content_creator/example_brand_guidelines.json",
        platforms: List[str] = ["twitter", "instagram", "linkedin"],
        keywords: List[str] = ["astronomy", "physics", "space"],
        time_zone: str = "America/New_York",
        dry_run: bool = False,
        human_review: bool = False,
        trend_scan_interval: int = 4,
        content_creation_interval: int = 24,
        max_posts_per_day: Dict[str, int] = None
    ):
        """
        Initialize the Gravity Engine with configuration constraints.
        
        Design Choice:
        Dependency Injection is used for directories to allow for easy testing environments.
        """
        self.logger = logging.getLogger("GravityEngine")
        
        # Infrastructure Configuration
        self.data_dir = data_dir
        self.cache_dir = cache_dir
        self.content_dir = content_dir
        self.logs_dir = logs_dir
        self.brand_file = brand_file
        
        # Strategic Configuration
        self.platforms = platforms
        self.keywords = keywords
        self.time_zone = time_zone
        self.dry_run = dry_run
        self.human_review = human_review
        self.trend_scan_interval = trend_scan_interval
        self.content_creation_interval = content_creation_interval
        
        # Default safety limits to prevent spam
        if max_posts_per_day is None:
            self.max_posts_per_day = {
                "twitter": 5,
                "instagram": 2,
                "linkedin": 1
            }
        else:
            self.max_posts_per_day = max_posts_per_day
        
        # Ensure infrastructure exists
        os.makedirs(data_dir, exist_ok=True)
        os.makedirs(cache_dir, exist_ok=True)
        os.makedirs(content_dir, exist_ok=True)
        os.makedirs(logs_dir, exist_ok=True)
        
        # Initialize the Agent Swarm
        self._bootstrap_agents()
        
        # Persistence Paths
        self.trend_report_path = os.path.join(data_dir, "trend_report.json")
        self.content_pool_path = os.path.join(data_dir, "content_pool.json")
        self.posting_history_path = os.path.join(logs_dir, "posting_history.json")
        
        # Runtime State
        self.running = False
        self.scheduler_thread = None
        
        if not os.path.exists(self.content_pool_path):
            self._init_content_pool()
        
        self.last_trend_scan = None
        self.last_content_creation = None
        
        self.logger.info("Gravity Engine initialized and ready.")
    
    def _bootstrap_agents(self):
        """
        Instantiates the worker agents.
        Each agent is capable of autonomous operation but reports back to this Engine.
        """
        try:
            # Market Intelligence Agent
            self.market_intelligence = MarketIntelligenceAgent(
                cache_duration=3600,
                relevant_topics=self.keywords
            )
            
            # Creative Strategy Agent
            self.creative_strategy = CreativeStrategyAgent(
                brand_guidelines_path=self.brand_file,
                openai_api_key=os.environ.get("OPENAI_API_KEY"),
                cache_dir=self.content_dir, # Using content dir for cache or separate if needed
                min_confidence_threshold=0.6
            )
            
            # Distribution Agent
            self.distribution_agent = DistributionAgent(
                post_log_path=os.path.join(self.logs_dir, "distribution_ledger.json"),
                cache_dir=self.cache_dir,
                time_zone=self.time_zone,
                auto_retry=True,
                max_retries=3,
                dry_run=self.dry_run
            )
            
            self.distribution_agent.execute_distribution_cycle()
            
            self.logger.info("Agent Swarm successfully bootstrapped.")
            
        except Exception as e:
            self.logger.critical(f"Critical Failure during agent bootstrap: {e}")
            raise
    
    def _load_brand_guidelines(self) -> Dict[str, Any]:
        """Loads strategic guidelines for content generation."""
        try:
            with open(self.brand_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            self.logger.error(f"Failed to load brand DNA from {self.brand_file}: {e}")
            return {}
    
    def _init_content_pool(self):
        """Initializes the staging area for generated content."""
        content_pool = {platform: [] for platform in self.platforms}
        try:
            with open(self.content_pool_path, 'w') as f:
                json.dump(content_pool, f, indent=2)
            self.logger.info("Content Staging Pool initialized.")
        except Exception as e:
            self.logger.error(f"Failed to initialize Content Pool: {e}")
    
    def _load_content_pool(self) -> Dict[str, List[Dict[str, Any]]]:
        try:
            with open(self.content_pool_path, 'r') as f:
                return json.load(f)
        except Exception as e:
            self.logger.error(f"Corrupt or missing content pool: {e}")
            return {platform: [] for platform in self.platforms}
    
    def _save_content_pool(self, content_pool: Dict[str, List[Dict[str, Any]]]):
        try:
            with open(self.content_pool_path, 'w') as f:
                json.dump(content_pool, f, indent=2)
        except Exception as e:
            self.logger.error(f"Failed to persist content pool: {e}")
    
    def collect_cross_platform_trends(self) -> bool:
        """
        Executes the Intelligence Cycle.
        
        Orchestrates the Market Intelligence Agent to scan, filter, and scoring trends.
        """
        try:
            self.logger.info(f"Initiating Intelligence Scan for vectors: {self.keywords}")
            
            # Execute Scan
            trends = self.market_intelligence.scan_trends(self.keywords)
            
            # PERSISTENCE
            with open(self.trend_report_path, 'w') as f:
                json.dump(trends, f, indent=2, cls=DateTimeEncoder)
            
            self.last_trend_scan = datetime.now()
            self.logger.info(f"Intelligence Report generated: {len(trends)} signals found.")
            return True
        
        except Exception as e:
            self.logger.error(f"Intelligence Cycle Phase Failure: {e}")
            return False
    
    def build_content_recommendations(self) -> bool:
        """
        Executes the Strategy Cycle.
        
        Feeds intelligence data into the Creative Strategy Agent to generate
        high-fidelity content candidates.
        """
        try:
            self.logger.info("Initiating Strategy Phase...")
            
            if not os.path.exists(self.trend_report_path):
                self.logger.warning("No fresh intelligence found. Triggering emergency scan.")
                if not self.collect_cross_platform_trends():
                    return False
            
            with open(self.trend_report_path, 'r') as f:
                trend_data = json.load(f)
            
            content_pool = self._load_content_pool()
            
            for platform in self.platforms:
                try:
                    self.logger.info(f"Synthesizing narrative for channel: {platform}")
                    
                    # Strategic Handoff
                    content = self.creative_strategy.generate_for_platform(
                        platform=platform,
                        trend_data=trend_data
                    )
                    
                    if content:
                        # Enriched Metadata
                        content['created_at'] = datetime.now().isoformat()
                        content['id'] = f"{platform}_{int(time.time())}_{os.urandom(4).hex()}"
                        content['used'] = False
                        # Placeholder for future confidence inheritance
                        content['strategy_confidence'] = "PENDING_REVIEW"
                        
                        content_pool[platform].append(content)
                        self.logger.info(f"Asset created for {platform}: {content.get('id')}")
                    else:
                        self.logger.warning(f"Strategy Agent returned null for {platform}")
                
                except Exception as e:
                    self.logger.error(f"Strategy Failure on {platform}: {e}")
            
            self._save_content_pool(content_pool)
            self.last_content_creation = datetime.now()
            self.logger.info("Strategy Phase Complete.")
            return True
        
        except Exception as e:
            self.logger.error(f"Critical Strategy Cycle Failure: {e}")
            return False
    
    def execute_distribution_cycle(self) -> bool:
        """
        Executes the Distribution Cycle.
        
        Calculates optimal time slots and pushes content to the Distribution Agent.
        """
        try:
            self.logger.info("Initiating Distribution Protocol...")
            
            content_pool = self._load_content_pool()
            
            has_content = False
            for platform in self.platforms:
                unused_content = [c for c in content_pool[platform] if not c.get('used', False)]
                if unused_content:
                    has_content = True
                    break
            
            if not has_content:
                self.logger.info("Content buffers empty. Requesting immediate Strategy Cycle.")
                if not self.build_content_recommendations():
                    return False
                content_pool = self._load_content_pool()
            
            # Optimization Loop
            for platform in self.platforms:
                unused_content = [c for c in content_pool[platform] if not c.get('used', False)]
                
                if not unused_content:
                    continue
                
                max_posts = self.max_posts_per_day.get(platform, 1)
                posts_to_schedule = min(len(unused_content), max_posts)
                
                # Time Slot Optimization
                post_scheduler = PostScheduler(time_zone=self.time_zone)
                
                posting_times = post_scheduler.get_bulk_schedule(
                    platform=platform,
                    count=posts_to_schedule,
                    from_time=datetime.now() + timedelta(minutes=15),
                    min_hours_between=3
                )
                
                for i in range(posts_to_schedule):
                    content_item = unused_content[i]
                    posting_time = posting_times[i]
                    
                    if self.human_review:
                        approved = self._request_human_verification(platform, content_item, posting_time)
                        if not approved:
                            self.logger.warning(f"Asset Rejected by Human Operator: {content_item['id']}")
                            continue
                    
                    self.logger.info(f"Scheduling asset {content_item['id']} for {posting_time}")
                    result = self.distribution_agent.schedule_distribution(
                        platform=platform,
                        content=content_item,
                        scheduled_time=posting_time,
                        post_id=content_item['id']
                    )
                    
                    if result.get('status') == 'scheduled':
                        content_item['used'] = True
                        content_item['scheduled_time'] = posting_time.isoformat()
                    else:
                        self.logger.error(f"Distribution Engine Refusal: {result}")
            
            self._save_content_pool(content_pool)
            self.logger.info("Distribution Protocol Complete.")
            return True
        
        except Exception as e:
            self.logger.error(f"Distribution Cycle Failure: {e}")
            return False
    
    def _request_human_verification(self, platform: str, content: Dict[str, Any], posting_time: datetime) -> bool:
        """
        Blocks execution for "Human-in-the-loop" verification.
        """
        try:
            print("\n" + "="*60)
            print(f"GRAVITY AI // MANUAL INTERVENTION // {platform.upper()} // {posting_time}")
            print("="*60)
            
            if platform == "twitter":
                print(f"COPY: {content.get('text', '')}")
            elif platform == "instagram":
                print(f"COPY: {content.get('caption', '')}")
            elif platform == "linkedin":
                print(f"COPY: {content.get('text', '')}")
            
            if 'image' in content:
                print("ASSET: [Visual Media Attached]")
            
            print("\nAuthorize this transmission? (y/n): ", end="")
            response = input().lower().strip()
            
            return response in ('y', 'yes')
        
        except Exception as e:
            self.logger.error(f"Verification Interface Error: {e}")
            return False
    
    def run_daily_pipeline(self):
        """Executes the standard daily operating procedure."""
        try:
            self.logger.info(">>> STARTING DAILY GRAVITY PIPELINE <<<")
            
            # Phase 1: Inteillgence
            if (self.last_trend_scan is None or 
                (datetime.now() - self.last_trend_scan).total_seconds() > self.trend_scan_interval * 3600):
                if not self.collect_cross_platform_trends():
                    self.logger.error("Pipeline HALT: Intelligence failure.")
                    return
            
            # Phase 2: Strategy
            if (self.last_content_creation is None or 
                (datetime.now() - self.last_content_creation).total_seconds() > self.content_creation_interval * 3600):
                if not self.build_content_recommendations():
                    self.logger.error("Pipeline HALT: Strategy failure.")
                    return
            
            # Phase 3: Distribution
            if not self.execute_distribution_cycle():
                self.logger.error("Pipeline ALERT: Distribution issues detected.")
                return
            
            self.logger.info(">>> DAILY PIPELINE SUCCESS <<<")
            
        except Exception as e:
            self.logger.critical(f"Unhandled Pipeline Exception: {e}")
    
    def ignite(self):
        """Starts the autonomous engine loop."""
        if self.running:
            return
        
        try:
            self.running = True
            
            schedule.every().day.at("08:00").do(self.run_daily_pipeline)
            
            for hour in range(8, 20, self.trend_scan_interval):
                schedule.every().day.at(f"{hour:02d}:00").do(self.collect_cross_platform_trends)
            
            # Initial boot sequence
            self.run_daily_pipeline()
            
            self.scheduler_thread = threading.Thread(
                target=self._scheduler_loop,
                daemon=True
            )
            self.scheduler_thread.start()
            
            self.logger.info("Gravity Engine is ONLINE and OBSERVING.")
            
        except Exception as e:
            self.logger.critical(f"Engine Ignition Failure: {e}")
            self.running = False
    
    def _scheduler_loop(self):
        self.logger.info("Internal Clock operational.")
        
        while self.running:
            try:
                schedule.run_pending()
                time.sleep(60)
            except Exception as e:
                self.logger.error(f"Clock Sync Error: {e}")
                time.sleep(300)
    
    def shutdown(self):
        if not self.running:
            return
        
        self.running = False
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5.0)
        
        self.distribution_agent.halt_distribution()
        self.logger.info("Gravity Engine SHUTDOWN complete.")
    
    def execute_manual_cycle(self):
        """Forced execution for debugging or demos."""
        self.run_daily_pipeline()


def parse_args():
    parser = argparse.ArgumentParser(description="Gravity AI - Social Intelligence Engine")
    
    parser.add_argument('--keywords', '-k', type=str, nargs='+', 
                        default=['astronomy', 'physics', 'space'],
                        help='Target semantic vectors')
    
    parser.add_argument('--platforms', '-p', type=str, nargs='+', 
                        default=['twitter', 'instagram', 'linkedin'],
                        choices=['twitter', 'instagram', 'linkedin'],
                        help='Target distribution channels')
    
    parser.add_argument('--brand-file', '-b', type=str, 
                        default='agents/content_creator/example_brand_guidelines.json',
                        help='Brand DNA configuration file')
    
    parser.add_argument('--time-zone', '-t', type=str, default='America/New_York',
                        help='Operational timezone')
    
    parser.add_argument('--dry-run', '-d', action='store_true',
                        help='Simulation Mode (No external API calls)')
    
    parser.add_argument('--human-review', '-r', action='store_true',
                        help='Require operator authorization')
    
    parser.add_argument('--trend-interval', type=int, default=4,
                        help='Intelligence cycle interval (hours)')
    
    parser.add_argument('--content-interval', type=int, default=24,
                        help='Strategy cycle interval (hours)')
    
    parser.add_argument('--daemon', action='store_true',
                        help='Run in autonomous daemon mode')
    
    parser.add_argument('--max-twitter', type=int, default=5,
                        help='Max daily volume: Twitter')
    
    parser.add_argument('--max-instagram', type=int, default=2,
                        help='Max daily volume: Instagram')
    
    parser.add_argument('--max-linkedin', type=int, default=1,
                        help='Max daily volume: LinkedIn')
    
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    
    logger.info("Initializing Gravity AI Core...")
    
    max_posts_per_day = {
        "twitter": args.max_twitter,
        "instagram": args.max_instagram,
        "linkedin": args.max_linkedin
    }
    
    engine = GravityEngine(
        brand_file=args.brand_file,
        platforms=args.platforms,
        keywords=args.keywords,
        time_zone=args.time_zone,
        dry_run=args.dry_run,
        human_review=args.human_review,
        trend_scan_interval=args.trend_interval,
        content_creation_interval=args.content_interval,
        max_posts_per_day=max_posts_per_day
    )
    
    try:
        if args.daemon:
            engine.ignite()
            
            while True:
                try:
                    time.sleep(1)
                except KeyboardInterrupt:
                    logger.info("Operator signal received. Initiating shutdown...")
                    engine.shutdown()
                    break
        else:
            engine.execute_manual_cycle()
    
    except Exception as e:
        logger.critical(f"Engine Failure: {e}")
    
    finally:
        if engine.running:
            engine.shutdown()
        logger.info("System Offline.") 