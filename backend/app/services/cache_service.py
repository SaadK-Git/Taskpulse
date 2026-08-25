from app.redis_client import redis_client,async_redis_client


import redis
import redis.asyncio as redis_async



# =====================================================
# REDIS NAMES
# =====================================================

def get_progress_key(job_id):

    return f"job:progress:value:{job_id}"


def get_progress_channel(job_id):

    return f"job:progress:channel:{job_id}"


# =====================================================
# PROGRESS VALUE
# =====================================================

def set_progress(job_id, progress):

    key = get_progress_key(job_id)

    redis_client.set(
        key,
        progress,
    )


def get_progress(job_id):

    key = get_progress_key(job_id)

    progress = redis_client.get(key)

    if progress is None:
        return None

    return int(progress)


# =====================================================
# PUB/SUB
# =====================================================

def publish_progress(job_id, progress):

    channel = get_progress_channel(job_id)

    redis_client.publish(
        channel,
        progress,
    )


def create_async_pubsub():

    return async_redis_client.pubsub()