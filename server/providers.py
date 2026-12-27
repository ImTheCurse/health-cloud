"""Wiring: builds the application's collaborators from configuration.

Classes elsewhere take their configuration through ``__init__`` and never read
settings themselves, which keeps them constructible in tests without an
environment. This module is the one place that bridges the two, and the caches
below are the only shared instances.
"""

import datetime as dt
from functools import lru_cache

from sqlmodel import Session

from server.aggregation.series import MeasurementReader
from server.auth.const import TOKEN_ISSUER
from server.auth.cookies import SessionCookies
from server.auth.google import GoogleOAuthClient
from server.auth.users import UserRepository
from server.config.const import LOCAL_ENV
from server.config.settings import get_settings
from server.crypto.data import DataCipher
from server.crypto.sessions import SessionTokenCodec
from server.crypto.tokens import TokenCipher
from server.db.avatars import AvatarRepository
from server.db.measurements import MeasurementRepository
from server.db.session import SessionDep
from server.health.client import HealthDataClient
from server.health.credentials import AccessTokens
from server.health.fetcher import Fetcher
from server.orchestration.client import FlowRuns, FlowTrigger
from server.orchestration.const import BACKFILL_DEPLOYMENT, FETCHER_DEPLOYMENT
from server.queue.publisher import NotificationPublisher
from server.rollup.hours import HeartRateHours
from server.webhooks.receiver import EndpointAuthorizer
from server.webhooks.signature import SignatureVerifier
from server.webhooks.util import authorization_value


@lru_cache
def get_token_cipher() -> TokenCipher:
    return TokenCipher.from_hex(get_settings().token_encryption_key)


@lru_cache
def get_data_cipher() -> DataCipher:
    """The cipher the encrypted column types resolve when a value is bound or read."""
    return DataCipher.from_hex(get_settings().data_encryption_key)


@lru_cache
def get_session_codec() -> SessionTokenCodec:
    return SessionTokenCodec(get_settings().session_secret, TOKEN_ISSUER)


@lru_cache
def get_oauth_client() -> GoogleOAuthClient:
    settings = get_settings()
    return GoogleOAuthClient(
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        redirect_uri=settings.google_redirect_uri,
    )


@lru_cache
def get_session_cookies() -> SessionCookies:
    settings = get_settings()
    return SessionCookies(
        secure=settings.cookie_secure,
        session_ttl=dt.timedelta(minutes=settings.session_ttl_minutes),
    )


@lru_cache
def get_endpoint_authorizer() -> EndpointAuthorizer:
    return EndpointAuthorizer(authorization_value(get_settings().webhook_auth_secret))


@lru_cache
def get_signature_verifier() -> SignatureVerifier:
    """Cached, so the keyset is fetched once per process rather than per call."""
    return SignatureVerifier()


@lru_cache
def get_publisher() -> NotificationPublisher:
    """The process-wide JetStream connection.

    Cached because the connection is meant to be long-lived: one warm link on
    one background event loop, opened in the app's lifespan. Constructing it
    does not connect -- ``start()`` does.

    Direct reads of the stream are enabled on a developer's machine, where
    browsing the queue is worth having, and nowhere else.
    """
    settings = get_settings()
    return NotificationPublisher(
        settings.nats_url, allow_direct=settings.environment == LOCAL_ENV
    )


@lru_cache
def get_flow_trigger() -> FlowTrigger:
    """The doorbell for the fetcher deployment, found by name.

    Cached so the underlying ``requests`` session -- and its connection pool --
    is reused, along with the deployment id once it has been looked up.
    Constructing it makes no call; the first ``trigger()`` does.
    """
    return FlowTrigger(
        api_url=get_settings().prefect_api_url, deployment_name=FETCHER_DEPLOYMENT
    )


@lru_cache
def get_backfill_trigger() -> FlowTrigger:
    """Starts the scheduled backfill's deployment, found by name on first use."""
    return FlowTrigger(
        api_url=get_settings().prefect_api_url, deployment_name=BACKFILL_DEPLOYMENT
    )


@lru_cache
def get_flow_runs() -> FlowRuns:
    """Reads flow runs, for the dashboard's backfill button."""
    return FlowRuns(get_settings().prefect_api_url)


@lru_cache
def get_health_client() -> HealthDataClient:
    """One ``requests`` session, and so one connection pool, for data reads."""
    return HealthDataClient()


def get_user_repository(session: SessionDep) -> UserRepository:
    return UserRepository(session, get_token_cipher())


def get_avatar_repository(session: SessionDep) -> AvatarRepository:
    return AvatarRepository(session)


def build_user_repository(session: Session) -> UserRepository:
    """Row access for ``users``, bound to one session."""
    return UserRepository(session, get_token_cipher())


def build_measurement_repository(session: Session) -> MeasurementRepository:
    """Decrypted reads of the measurement tables, bound to one session."""
    return MeasurementRepository(session)


def build_measurement_reader(session: Session, health_user_id: str) -> MeasurementReader:
    """One user's measurements, bound to one session. Not cached: per request."""
    return MeasurementReader(
        build_measurement_repository(session),
        health_user_id,
        HeartRateHours(session),
    )


def build_fetcher(session: Session) -> Fetcher:
    """The unit of work, bound to one database session.

    Not cached: a ``Session`` is not shareable between units of work, and the
    fetcher holds one. Everything expensive inside it -- the HTTP session, the
    cipher -- is cached separately.
    """
    settings = get_settings()
    repository = build_user_repository(session)
    tokens = AccessTokens(
        repository,
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
    )
    return Fetcher(get_health_client(), tokens, session)
