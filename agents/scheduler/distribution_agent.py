"""
DistributionAgent - The Logistics & Operations Hub of Gravity AI.

This agent handles the final mile of the pipeline: Simulated or Real-world 
content delivery.

Engineer Ownership:
Safety First. By default, this system operates in 'Simulation' mode (dry_run=True).
We log 'POSTED' events to local JSON ledgers rather than risking API spam during
development.
"""

import logging
import os
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union
import threading
import queue

from .platform_posters.twitter_poster import TwitterPoster
from .platform_posters.instagram_poster import InstagramPoster
from .platform_posters.linkedin_poster import LinkedInPoster
from .post_scheduler import PostScheduler

logger = logging.getLogger("Gravity_Distribution")

class DistributionAgent:
    """
    Autonomous logistics unit for content delivery.
    
    Architecture Note:
    Uses a PriorityQueue for scheduling to ensure strictly ordered execution
    based on optimal engagement windows.
    """
    
    def __init__(
        self,
        post_log_path: str = "logs/distribution_ledger.json",
        cache_dir: str = "cache",
        time_zone: str = "UTC",
        auto_retry: bool = True,
        max_retries: int = 3,
        dry_run: bool = True # Default to Safety
    ):
        """
        Initialize the Distribution Unit.
        
        Args:
            dry_run: Critical safety switch. If True, no network calls are made to social APIs.
        """
        
        # Configuration
        self.post_log_path = post_log_path
        self.cache_dir = cache_dir
        self.time_zone = time_zone
        self.auto_retry = auto_retry
        self.max_retries = max_retries
        self.dry_run = dry_run
        
        # Initialize post log directory
        os.makedirs(os.path.dirname(post_log_path), exist_ok=True)
        
        # Initialize platform posters
        self._init_platform_posters()
        
        # Initialize scheduler
        self.scheduler = PostScheduler(time_zone=time_zone)
        
        # Queue for scheduled posts
        self.post_queue = queue.PriorityQueue()
        
        # Threading control
        self.running = False
        self.scheduler_thread = None
        
        logger.info(f"Distribution Unit Online. Mode: {'[SIMULATION]' if dry_run else '[LIVE NETWORK]'}")
    
    def _init_platform_posters(self) -> None:
        """Initialize platform-specific gateways."""
        try:
            self.twitter_poster = TwitterPoster(cache_dir=self.cache_dir, dry_run=self.dry_run)
            self.instagram_poster = InstagramPoster(cache_dir=self.cache_dir, dry_run=self.dry_run)
            self.linkedin_poster = LinkedInPoster(cache_dir=self.cache_dir, dry_run=self.dry_run)
            logger.info("Platform gateways initialized successfully")
        except Exception as e:
            logger.error(f"Gateway Initialization Failed: {e}")
            raise
    
    def schedule_distribution(
        self, 
        content: Dict[str, Any],
        platform: str,
        scheduled_time: Optional[datetime] = None,
        post_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Queues an asset for future distribution.
        
        Legacy Alias: schedule_post
        """
        # Validate platform
        if platform.lower() not in ["twitter", "instagram", "linkedin"]:
            logger.error(f"Unknown Protocol: {platform}")
            return {"error": f"Unsupported platform: {platform}"}
        
        # Generate post ID if not provided
        if not post_id:
            post_id = f"{platform}_{int(time.time())}_{os.urandom(4).hex()}"
        
        # Determine scheduled time if not specified
        if scheduled_time is None:
            scheduled_time = self.scheduler.get_optimal_time(platform)
            logger.info(f"Optimal Slot Calculated: {scheduled_time.strftime('%H:%M')} for {platform}")
        
        # Create the schedule entry
        schedule_entry = {
            "post_id": post_id,
            "platform": platform.lower(),
            "content": content,
            "scheduled_time": scheduled_time.isoformat(),
            "status": "scheduled",
            "retry_count": 0,
            "created_at": datetime.now().isoformat(),
            "mode": "SIMULATION" if self.dry_run else "LIVE"
        }
        
        # Add to queue (using timestamp as priority)
        priority = scheduled_time.timestamp()
        self.post_queue.put((priority, schedule_entry))
        
        # Log the scheduled post
        self._log_transaction(schedule_entry)
        
        logger.info(f"Asset {post_id} queued for {platform} at {scheduled_time}")
        
        return {
            "status": "scheduled",
            "post_id": post_id,
            "platform": platform,
            "scheduled_time": scheduled_time.isoformat()
        }
    
    def schedule_multi_platform(
        self,
        content_by_platform: Dict[str, Dict[str, Any]],
        scheduled_times: Optional[Dict[str, datetime]] = None,
        stagger_minutes: int = 15,
    ) -> List[Dict[str, Any]]:
        """
        Schedule posts across multiple platforms.
        
        Args:
            content_by_platform: Dictionary mapping platforms to content
            scheduled_times: Optional dictionary of custom times per platform
            stagger_minutes: Minutes to stagger posts if using optimal times
            
        Returns:
            List of scheduling results
        """
        results = []
        
        # Determine base time for staggering if no specific times
        base_time = None
        if scheduled_times is None:
            scheduled_times = {}
            base_time = datetime.now().replace(second=0, microsecond=0) + timedelta(minutes=5)
        
        # Schedule each platform's content
        for i, (platform, content) in enumerate(content_by_platform.items()):
            # Get scheduled time (custom or staggered)
            if platform in scheduled_times:
                scheduled_time = scheduled_times[platform]
            elif base_time:
                # Stagger posts by platform to avoid simultaneous posting
                scheduled_time = base_time + timedelta(minutes=i * stagger_minutes)
            else:
                scheduled_time = None
            
            # Schedule the post
            result = self.schedule_distribution(
                content=content,
                platform=platform,
                scheduled_time=scheduled_time
            )
            
            results.append(result)
        
        return results
    
    def execute_distribution_cycle(self) -> None:
        """
        Spin up the distribution daemon.
        
        Legacy Alias: start_scheduler
        """
        if self.running:
            logger.warning("Distribution Daemon already active.")
            return
        
        self.running = True
        self.scheduler_thread = threading.Thread(
            target=self._daemon_loop,
            daemon=True
        )
        self.scheduler_thread.start()
        logger.info("Distribution Daemon Started.")
    
    def halt_distribution(self) -> None:
        """Stop the daemon."""
        if not self.running:
            logger.warning("Distribution Daemon not running")
            return
        
        self.running = False
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5.0)
            logger.info("Distribution Daemon Stopped.")
    
    def distribute_now(
        self, 
        content: Dict[str, Any],
        platform: str,
        post_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Immediate execution bypass."""
        # Generate post ID if not provided
        if not post_id:
            post_id = f"{platform}_{int(time.time())}_{os.urandom(4).hex()}"
        
        logger.info(f"IMMEDIATE DISPATCH: Sending {post_id} to {platform}...")
        
        # Create post record
        post_record = {
            "post_id": post_id,
            "platform": platform.lower(),
            "content": content,
            "scheduled_time": datetime.now().isoformat(),
            "status": "posting",
            "retry_count": 0,
            "created_at": datetime.now().isoformat(),
            "mode": "SIMULATION" if self.dry_run else "LIVE"
        }
        
        # Perform the post
        result = self._execute_gateway_call(post_record)
        
        # Update the record with result
        post_record.update({
            "status": "posted" if result.get("success") else "failed",
            "result": result,
            "posted_at": datetime.now().isoformat()
        })
        
        # Log the completed post
        self._log_transaction(post_record)
        
        return result
    
    def _daemon_loop(self) -> None:
        """The heartbeat of the distribution system."""
        logger.info("Daemon loop started")
        
        while self.running:
            try:
                # Check if we have posts due for execution
                now = datetime.now()
                
                # Peek at the next item without dequeuing
                if not self.post_queue.empty():
                    priority, next_post = self.post_queue.queue[0]
                    scheduled_time = datetime.fromisoformat(next_post["scheduled_time"])
                    
                    # If it's time to post, dequeue and process
                    if scheduled_time <= now:
                        # Remove from queue
                        self.post_queue.get() # Consume
                        
                        # Execute the post
                        logger.info(f"Releasing Asset {next_post['post_id']} for distribution...")
                        
                        # Process in a separate thread to not block the scheduler
                        threading.Thread(
                            target=self._process_post_thread,
                            args=(next_post,),
                            daemon=True
                        ).start()
                
                # Sleep briefly to avoid CPU spinning
                time.sleep(1.0)
                
            except Exception as e:
                logger.error(f"Daemon Exception: {e}")
                # Sleep a bit longer after an error
                time.sleep(5.0)
    
    def _process_post_thread(self, post: Dict[str, Any]) -> None:
        """Worker thread for a single post."""
        try:
            # Update status to 'posting'
            post["status"] = "posting"
            self._log_transaction(post)
            
            # Execute the post
            result = self._execute_gateway_call(post)
            
            # Update the post record
            post.update({
                "status": "posted" if result.get("success") else "failed",
                "result": result,
                "posted_at": datetime.now().isoformat()
            })
            
            # Handle retry if needed
            if not result.get("success") and self.auto_retry and post["retry_count"] < self.max_retries:
                retry_delay = min(5 * 2 ** post["retry_count"], 60)  # Exponential backoff
                
                logger.warning(
                    f"Distribution Failed. Retrying ({post['retry_count'] + 1}/{self.max_retries})... "
                    f"Post {post['post_id']} failed, scheduling retry in {retry_delay} minutes"
                )
                
                # Update for retry
                post["retry_count"] += 1
                post["status"] = "scheduled_retry"
                post["scheduled_time"] = (datetime.now() + timedelta(minutes=retry_delay)).isoformat()
                
                # Add back to queue with new priority
                priority = datetime.fromisoformat(post["scheduled_time"]).timestamp()
                self.post_queue.put((priority, post))
            
            # Log the final result
            self._log_transaction(post)
            
        except Exception as e:
            logger.error(f"Worker Thread Failed: {e}")
            post["status"] = "error"
            post["error"] = str(e)
            self._log_transaction(post)
    
    def _execute_gateway_call(self, post: Dict[str, Any]) -> Dict[str, Any]:
        """Routes the payload to the correct platform adapter."""
        platform = post["platform"].lower()
        content = post["content"]
        post_id = post["post_id"]
        
        try:
            if platform == "twitter":
                return self.twitter_poster.post(content, post_id)
            elif platform == "instagram":
                return self.instagram_poster.post(content, post_id)
            elif platform == "linkedin":
                return self.linkedin_poster.post(content, post_id)
            else:
                return {"success": False, "error": f"Unknown Protocol: {platform}"}
        except Exception as e:
            logger.error("Error executing post to %s: %s", platform, str(e))
            return {"success": False, "error": str(e), "post_id": post_id}
    
    def _log_transaction(self, entry: Dict[str, Any]) -> None:
        """Audit trail for all distribution events."""
        try:
            log_data = self._load_post_log()
            
            # Add/update this post
            post_id = entry["post_id"]
            log_data[post_id] = entry
            
            # Save back to file
            self._save_post_log(log_data)
            
        except Exception as e:
            logger.error(f"Audit Log Failure: {e}") 
            # Non-blocking, we don't crash main thread for logging failure
    
    def _load_post_log(self) -> Dict[str, Any]:
        """Load the post log from file."""
        if not os.path.exists(self.post_log_path):
            return {}
        
        try:
            with open(self.post_log_path, 'r') as f:
                return json.load(f)
        except Exception as e:
            logger.error("Error loading post log: %s", str(e))
            return {}
    
    def _save_post_log(self, post_log: Dict[str, Any]) -> None:
        """Save the post log to file."""
        try:
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(self.post_log_path), exist_ok=True)
            
            with open(self.post_log_path, 'w') as f:
                json.dump(post_log, f, indent=2)
        except Exception as e:
            logger.error("Error saving post log: %s", str(e))
    
    def get_posting_history(
        self, 
        platform: Optional[str] = None,
        status: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> List[Dict[str, Any]]:
        """
        Get posting history with optional filters.
        
        Args:
            platform: Filter by platform
            status: Filter by status (scheduled, posted, failed, etc.)
            start_date: Filter by posts after this date
            end_date: Filter by posts before this date
            
        Returns:
            List of post records matching the filters
        """
        post_log = self._load_post_log()
        
        # Convert to list and sort by scheduled time
        posts = list(post_log.values())
        posts.sort(key=lambda x: x.get("scheduled_time", ""), reverse=True)
        
        # Apply filters
        filtered_posts = []
        for post in posts:
            # Platform filter
            if platform and post.get("platform") != platform.lower():
                continue
            
            # Status filter
            if status and post.get("status") != status:
                continue
            
            # Date filters
            post_time = None
            if "scheduled_time" in post:
                try:
                    post_time = datetime.fromisoformat(post["scheduled_time"])
                except (ValueError, TypeError):
                    continue
            
            if start_date and (not post_time or post_time < start_date):
                continue
                
            if end_date and (not post_time or post_time > end_date):
                continue
            
            filtered_posts.append(post)
        
        return filtered_posts