<p align="center">
  <img src="https://raw.githubusercontent.com/KdG-OCDI/snakeboot/main/docs/logo.png" alt="snakeboot: a snake coiled into a boot" width="320">
</p>

# snakeboot

Spring Boot ergonomics for hexagonal Python applications, wired by [wireup](https://github.com/maldoinc/wireup),
with FastAPI, SQLAlchemy and Alembic underneath.

snakeboot imitates the basics of Spring Boot, not Spring itself. Each part is a handful of small
classes you can read in an afternoon, and none of them knows anything about your domain.

An application speaks snakeboot, never the frameworks underneath: its entry points, controllers, entities,
repositories, migrations, commands, listeners, configuration and tests import nothing of FastAPI, Starlette,
SQLAlchemy, Alembic or wireup. snakeboot binds them, so another framework means another binding, not other
applications. The one library an application does share with snakeboot is Pydantic: a request body, a message and a
`Section` are Pydantic models.

| snakeboot | Spring Boot | Needs |
|---|---|---|
| `@transactional`, `Propagation`, `after_commit` | `@Transactional`, `Propagation`, `TransactionSynchronization.afterCommit` | nothing |
| `@application_root`, `ComponentScan` | `@SpringBootApplication`, `@ComponentScan` | nothing |
| `@component`, `@service`, `@repository`, `@bean`, `Qualifier` | `@Component`, `@Service`, `@Repository`, `@Bean`, `@Qualifier` | wireup |
| `scope="request"`, `RequestScopeNotActiveError` | `@RequestScope`, Spring's scoped proxy | wireup |
| `ApplicationEventPublisher`, `@event_listener`, `@transactional_event_listener` | the same names | wireup |
| `@application_module_listener`, the event publication registry | Spring Modulith's `@ApplicationModuleListener`, `EventPublicationRegistry` (a transactional outbox) | wireup; `snakeboot[data]` for the registry |
| `@configuration_properties`, `Section`, `application-<profile>.toml` | `@ConfigurationProperties`, profiles | `snakeboot[configuration]` |
| `ServerProperties`, `DatabaseProperties`, `CacheProperties` | `server.*`, `spring.datasource.*`, `spring.data.redis.*` | `snakeboot[configuration]` |
| `snakeboot.boot`: `run`, `python -m myapp serve` | `SpringApplication.run`, auto-configuration, the embedded server | `snakeboot[web]` |
| `@rest_controller`, `@route.get(status=...)`, `@rest_controller_advice`, `@exception_handler` | `@RestController`, `@GetMapping`, `@ResponseStatus`, `@RestControllerAdvice`, `@ExceptionHandler` | `snakeboot[web]` |
| `Principal`, `BearerAuthentication` | `@AuthenticationPrincipal`, a `SecurityFilterChain` bean | `snakeboot[web]` |
| `@roles_allowed`, `Principal.roles`, `SecurityContext` | `@RolesAllowed`, `hasRole`, `SecurityContextHolder` | `snakeboot[web]` |
| `[cors]`, `CorsProperties` | a `CorsRegistry` | `snakeboot[web]` |
| `[server.session]`, `Session`, `Redirect` | `HttpSession` with Spring Session JDBC, Spring Security's `CookieCsrfTokenRepository`, `"redirect:/"` | `snakeboot[web]`; `snakeboot[data]` for the table |
| `[server.headers]`, `static/` | Spring Security's `headers()`, static resources in `classpath:/static/` | `snakeboot[web]` |
| `/health`, `/health/liveness`, `/health/readiness`, `HealthIndicator` | Actuator's health endpoint and probes, `HealthIndicator` | `snakeboot[web]` |
| `/metrics`, `MeterRegistry` | Actuator's `/actuator/prometheus`, Micrometer | `snakeboot[web]` |
| `TraceContext`, `traceparent`, `[logging] format = "ecs"` | Micrometer Tracing, structured logging | `snakeboot[configuration]` |
| `InvalidRequestError`, `RequestProblem` | `MethodArgumentNotValidException` | `snakeboot[web]` |
| `ServerSentEvents`, `ServerSentEvent` | `SseEmitter`, `ServerSentEvent` | `snakeboot[web]` |
| `@entity`, `Id`, `Column`, `Index`, `CreatedDate`, `LastModifiedDate` | `@Entity`, `@Id`, `@Column`, `@Index`, `@CreatedDate`, `@LastModifiedDate` | `snakeboot[data]` |
| `@entity(..., schema=...)` | `@Table(schema = ...)` | `snakeboot[data]` |
| `UniqueConstraint`, `ForeignKey`, `BigInt`, `SmallInt` | `@UniqueConstraint`, `@JoinColumn` with `@ForeignKey` and `@OnDelete`, `long`, `short` | `snakeboot[data]` |
| `Version`, `CreatedBy`, `LastModifiedBy`, `OptimisticLockingFailureError` | `@Version`, `@CreatedBy`, `@LastModifiedBy`, `OptimisticLockingFailureException` | `snakeboot[data]` |
| `CrudRepository`, derived queries, `@query`, `@lock`, `PageRequest` | Spring Data's `CrudRepository`, query methods, `@Query(nativeQuery = true)`, `@Lock`, `Pageable` | `snakeboot[data]` |
| `migrate`, `make_migration`, `migrations/V1__*.sql`, `migrations/postgresql/` | Flyway, its `{vendor}` locations | `snakeboot[data]` |
| `Vector` | Spring AI's pgvector store | `snakeboot[data,vector]` |
| `Cache`, `InMemoryCache` | Spring's `Cache`, `RedisCacheManager` | `snakeboot[cache]` for Redis |
| `JwtBearerAuthentication`, `OAuth2Properties` | `spring-boot-starter-oauth2-resource-server` | `snakeboot[oauth2]` |
| `CommandLineRunner`, `CommandLineError` | Spring Shell's `@Command`: one command, chosen on the command line (not Spring Boot's runners, which all run at every start) | wireup |
| `Lifecycle`, `ApplicationReadyEvent`, `run_lifecycle` | `SmartLifecycle`, `ApplicationReadyEvent`, an application without the web starter | wireup |
| `@scheduled`, `SchedulingProperties` | `@Scheduled` | `snakeboot[configuration]` |
| `[events]`, `EventsProperties` | `spring.modulith.events.*` | `snakeboot[data]` |
| `@scheduler_lock` | ShedLock's `@SchedulerLock` | `snakeboot[data]` |
| `@rabbit_listener`, `RabbitTemplate`, `RejectAndDontRequeueError` | `@RabbitListener`, `RabbitTemplate`, `AmqpRejectAndDontRequeueException` | `snakeboot[rabbitmq]` |
| `@externalized("exchange::key")` | Spring Modulith's `@Externalized`, event externalization for AMQP | `snakeboot[rabbitmq]`; `snakeboot[data]` for the outbox |
| `@rabbit_stream_listener`, `StreamOffsets` | a RabbitMQ stream consumer, like a Kafka consumer with committed offsets | `snakeboot[rabbitmq]`; `snakeboot[data]` for the offsets |
| `@openapi_definition` | springdoc's `@OpenAPIDefinition` | nothing |
| `@application_test`, `Autowired`, `@test_component`, `TestApplication` | `@SpringBootTest`, `@Autowired`, `@TestComponent` with `@Primary`, `@AutoConfigureTestDatabase`, `MockMvc` | `snakeboot[testing]` |
| `MockComponent`, `SpyComponent`, `when`, `verify` | `@MockitoBean`, `@MockitoSpyBean`, Mockito's `when` and `verify` | `snakeboot[testing]` |
| `signed_in_as`, `RecordingTransactionManager`, `declared_classes` | spring-security-test's `jwt()`, spring-test | `snakeboot[testing]` |
| `PublishedEvents`, `InProcessRabbitTemplate` | Spring's `ApplicationEvents`, Spring Modulith's `PublishedEvents`, Spring AMQP's `TestRabbitTemplate` | `snakeboot[testing]` |
| `PostgreSQLContainer`, `TestEnvironment` | Testcontainers' `PostgreSQLContainer` with `@ServiceConnection`, Flyway in tests, `ddl-auto=validate`, `@ActiveProfiles` | `snakeboot[testing,testcontainers]` |
| `@web_test`, `@application_module_test` | `@WebMvcTest`, Spring Modulith's `@ApplicationModuleTest` | `snakeboot[testing]` |
| `LocalServer`, `eventually`, `AuthorizationServer` | `webEnvironment = RANDOM_PORT`, `@LocalServerPort`, Awaitility, a mock JWT issuer | `snakeboot[testing]`, with `oauth2` for the issuer |

## Install

```bash
uv add "snakeboot[configuration,web,data]"
uv add "snakeboot[configuration,web,data,rabbitmq,oauth2]"   # with RabbitMQ and Keycloak's tokens
uv add --dev "snakeboot[testing,testcontainers]"            # @application_test, on PostgreSQL in Docker too
```

## A tour

**The application.** A class marked with `@application_root`, like `@SpringBootApplication`, is the application.
Its component scan decides what goes into the container: the package of the class, or the packages `base_packages`
names. The scan skips the server entry points (`wsgi.py`, `asgi.py`) and adds the components snakeboot provides
itself (the event publisher, the lifecycle, the scheduler, `serve`, `run_lifecycle`). `run`, from
`snakeboot.boot`, runs a command, like `SpringApplication.run`: `python -m myapp serve` starts the web server where
`[server]` says, as Spring Boot starts its embedded server, so the application holds no server entry point.
`snakeboot.boot` is the one place that names the frameworks underneath.

`serve` and `run_lifecycle`, the processes that keep running, print snakeboot's banner above their first log line,
like Spring Boot's. `[server] banner = false` leaves it out, like `spring.main.banner-mode=off`, and so does
`[logging] format = "ecs"`, whose log store reads one JSON object per line.

```python
# myapp/myapp_application.py
@openapi_definition(title="My service", version="1.0.0")
@application_root(base_packages=("myapp_core",))
class MyApplication: ...


# myapp/__main__.py: python -m myapp serve, python -m myapp migrate, python -m myapp help
from snakeboot.boot import run

run(MyApplication)
```

The application writes no settings and no URLs. `snakeboot.boot` reads `application.toml` in the application package,
builds wireup's container from the component scan, and adds what the tables ask for, like Spring Boot's
conditional auto-configuration: SQLAlchemy and the transaction manager of `@transactional` with `[database]`, Redis
with `[cache]`, RabbitMQ with `[rabbitmq]`. An application without a table imports none of those. The REST API lives
under `/api/` (Swagger UI at `/api/docs`), next to `/health` and `/metrics`.

**Components.** A class joins the container under the name of what it is, like the annotations of
`org.springframework.stereotype`: `@service` for a use case, `@repository` for the adapter of a repository port,
`@component` for anything else. The three do the same: the class is built once, its constructor receives its
dependencies by type, and a missing one stops the start. `as_type` names the port others ask for, as a Spring bean is
found by the interface it implements; a class that does not extend the abstract class it names is refused when its
module is imported. `@bean` is a function that builds a component, like a `@Bean` method: for a class the application
does not own. `qualifier` tells two components of one type apart, and a parameter asks for one with `Qualifier`.

```python
@service
class PlaceBidUseCase:
    def __init__(self, auctions: AuctionRepositoryPort, clock: ClockPort) -> None: ...


@repository(as_type=AuctionRepositoryPort)
class AuctionPersistenceAdapter(AuctionRepositoryPort):
    def __init__(self, records: AuctionRecords) -> None: ...  # a CrudRepository needs no decorator


@bean(qualifier="templates")
def template_opener(properties: DownloadProperties) -> OpenerDirector: ...


@component
class TemplateDownloadAdapter:
    def __init__(self, opener: Annotated[OpenerDirector, Qualifier("templates")]) -> None: ...
```

Inheritance alone registers nothing. Spring injects a bean wherever its type fits, so implementing an interface is
enough there; here a class is a component of its own type only, and `as_type` names the port it is also found by.
Implementing a Protocol or extending an ABC says what a class can do, `as_type` says what the container hands out:
without it, `PlaceBidUseCase` above stops the start, as nobody provides an `AuctionRepositoryPort`. Two
implementations of one port each name a `qualifier`, and a parameter asks for one with `Qualifier`; snakeboot has no
`@Primary`, so an unqualified request for a port with only qualified implementations stops the start too.

`@bean` registers a factory; it does not remember its calls. The container calls it once and hands its result to
everyone who asks, but calling the function yourself is a plain Python call that builds a new object each time, like a
`@Bean` method of Spring's lite mode (`@Configuration(proxyBeanMethods = false)`), not of a proxied `@Configuration`. A
factory that needs another component takes it as a parameter rather than calling the other factory:

```python
@bean
def http_client(properties: DownloadProperties) -> HttpClient: ...


@bean
def template_opener(client: HttpClient) -> OpenerDirector: ...  # not: http_client(...)
```

**One per call.** `scope="request"` on a stereotype builds a component once per HTTP call instead of once, like
`@RequestScope`: the first time the call uses it, and it is dropped when the call ends. A component built once
receives a proxy that hands every attribute to the call's own instance, so a per-call cache, or a choice made once per
call from the caller (`SecurityContext.current()` in the constructor), is injected like any other component, without
`contextvars` of the application's own. Outside an HTTP call (a command, a listener, a scheduled method) the proxy
raises `RequestScopeNotActiveError`, as Spring says "Scope 'request' is not active"; a test opens a scope of its own
with `with app.request_scope():`. The proxy hands over attributes and methods, not Python's operators.

```python
@repository(as_type=CanonicalDatasetPort, scope="request")
class RequestScopedDatasetCache(CanonicalDatasetPort):
    def __init__(self, datasets: DatasetStore) -> None:
        self._read: dict[str, Dataset] = {}  # read once per call, however often the call asks


@component(scope="request")
class ReferenceDataChoice:
    def __init__(self) -> None:
        caller = SecurityContext.current()
        self.version = "draft" if caller is not None and caller.has_role("admin") else "published"
```

A controller, a listener, a command, a `Lifecycle` and a section are components by their own decorator or base class
and take none of these. wireup stays underneath, so its own `@injectable` still works where an application has it;
`stereotype_of` tells an architecture test what a class declared.

**Where the files live.** The application package is the package of the class marked with `@application_root`, also
when `base_packages` names others: `myapp` in the example above, not `myapp_core`. It is to snakeboot what the root of
the classpath is to Spring Boot. Python compiles nothing apart, so there is no `src/main/resources`: snakeboot reads
its files as package data, and a source checkout and an installed wheel find them alike.

```text
myapp/                              the application package
├── __main__.py                     run(MyApplication)
├── myapp_application.py            @application_root
├── application.toml                every value the application runs with
├── application-local.toml          what the profile "local" changes
└── games/                          a bounded context
    ├── game_record.py              @entity
    └── migrations/
        └── V1__create_games.sql    next to the entities whose tables it creates
```

| File | Where | Spring Boot |
|---|---|---|
| `application.toml`, `application-<profile>.toml` | in the application package | `src/main/resources/application.yml`, `application-<profile>.yml` |
| `migrations/V<n>__<description>.sql` | next to the module of the entities whose tables they change | `src/main/resources/db/migration/` |
| `static/` | in the application package: the files the server serves, a built frontend | `src/main/resources/static/` |
| `templates/` | reserved in the application package, for when snakeboot renders pages | `src/main/resources/templates/` |

The migrations stay with their entities rather than in one place, so each bounded context keeps its own schema;
`make_migration` writes into that directory, and `--into` chooses one when the entities live in several. Moving the
application class into another package moves where `application.toml` is looked for.

**Typed configuration.** A `Section` (a frozen Pydantic model that refuses unknown keys, the base class of every
configuration model) is bound to one table of `application.toml`, like `@ConfigurationProperties`. A section is a
component of the module that declares it: when the component scan puts that module in the container, the section
comes along, like `@ConfigurationPropertiesScan`, and an adapter asks for it by type.

```python
@configuration_properties("chatbot")
class ChatbotProperties(Section):
    model: str  # no default: the value is in application.toml
    llm: LanguageModelProperties  # a nested Section is the table [chatbot.llm]
```

```toml
[server]
host = "0.0.0.0"            # where `serve` listens: every interface, as in a container
port = 8000
workers = 2                 # processes, each with its own listeners and scheduled methods
debug = false
allowed_hosts = ["*"]       # or "games.example.com", "*.example.com"
log_level = "INFO"
max_upload_size = "20MB"    # optional: the largest UploadedFile, 1 MiB without it
max_request_size = "1GB"    # optional: the largest form, every file together; no limit without it
max_upload_parts = 2500     # optional: the most files and fields of one form, 2000 without it
banner = false              # optional: without it, serve and run_lifecycle print snakeboot's banner

[database]                  # PostgreSQL; the password comes from DATABASE__PASSWORD
host = "db"
port = 5432
name = "tictactoe"
user = "tictactoe"
```

A service that runs on one machine (a demo, a small tool) keeps its database in one SQLite file instead:
`[database] file = "myapp.sqlite3"`, relative to the directory it starts in. A transaction then takes SQLite's write
lock when it begins, so threads that write at once wait for each other; the migrations are SQL in SQLite's dialect.

The values come from three places, a later one overriding an earlier one key by key:

| Source | Holds | Spring Boot |
|---|---|---|
| `application.toml` in the package | every value the application runs with in production | `application.yml` |
| `application-<profile>.toml`, when `SNAKEBOOT_PROFILE` names one | what differs on a developer machine, say | `application-local.yml`, `SPRING_PROFILES_ACTIVE` |
| environment variables `SECTION__KEY__SUBKEY` | secrets and addresses of one deployment | relaxed binding |

Nothing else is read: no `.env` file, no default in code, no command line. The start stops when a model does
not extend `Section`, changes its `model_config` or has a default; when a file or a value is missing; when a key
or a table is unknown (a typo in `application.toml` or in `CHATBOT__LLM__MODLE`). Outside an application,
`load_configuration(ChatbotProperties, package="myapp")` reads the sections it is given.

This is narrower than Spring Boot on purpose: every value an application runs with is in one file a reader can open.

| | snakeboot | Spring Boot |
|---|---|---|
| Sources | `application.toml`, one profile file, environment variables | also command-line arguments, external files, system properties, ... |
| `application.toml` | required | optional |
| A default of an application's own section | refused: the default belongs in `application.toml` | a field initialiser or `@DefaultValue` |
| An unknown key or table | stops the start | ignored |
| Active profiles | at most one, `SNAKEBOOT_PROFILE=local` | several, `SPRING_PROFILES_ACTIVE=local,debug` |
| What a profile selects | configuration values only | also beans, with `@Profile` |

The optional tables of snakeboot itself (`[events]`, `max_upload_size`, `banner`, ...) do have defaults: they are
snakeboot's, not the application's. An application's default is a value in `application.toml`, which an environment
variable overrides for one deployment:

```toml
[chatbot]
model = "small"             # the default; CHATBOT__MODEL=large overrides it
```

`model: str = "small"` stops the start (`... has a default`), so does `SNAKEBOOT_PROFILE=local,debug` (one profile at
a time) and a profile without its file (`application-local.toml` missing).

**Entities and repositories.** An entity is a plain dataclass that a table keeps, like a JPA `@Entity`; a repository is
an interface, a Protocol that extends `CrudRepository`, which snakeboot implements when its module is imported, like
Spring Data. Its methods are derived from their names (`find_by`, `count_by`, `exists_by`, `delete_by`, conditions
joined by `_and_` and `_or_`, keywords such as `less_than_equal`, `in`, `is_null` and `containing`, then `order_by`);
the return annotation says what a method returns. `@query` writes the SQL itself, `@lock` locks the rows read. A name
snakeboot cannot read, a field the entity lacks or a parameter too many stops the start. The implementation is the
component of the interface, so an adapter asks for the interface by type and maps its records to the domain.

```python
@entity("tictactoe_game", indexes=(Index("tictactoe_game_waiting_idx", "status", "join_deadline"),))
@dataclass
class GameRecord:
    game_id: Annotated[UUID, Id()]  # Id(generated=True) for a number the database gives
    status: Annotated[str, Column(length=16)]
    board: list[str]  # list, dict and Any are JSON; Json() makes any field JSON
    join_deadline: datetime | None  # with its time zone; None is an empty column
    updated_at: Annotated[datetime | None, LastModifiedDate()] = None


class GameRecords(CrudRepository[GameRecord, UUID], Protocol):
    @lock(LockMode.PESSIMISTIC_WRITE)
    def find_by_status_and_join_deadline_less_than_equal(self, status: str, deadline: datetime) -> list[GameRecord]: ...

    def find_first_by_order_by_updated_at_desc(self) -> GameRecord | None: ...

    def count_by_status(self, status: str) -> int: ...

    @query("SELECT status, COUNT(*) AS games FROM tictactoe_game GROUP BY status")
    def games_per_status(self) -> list[StatusCount]: ...  # any class made from the columns by name
```

`save` inserts or updates by identifier, like Spring Data's; every call joins the transaction of the running
`@transactional`, or runs in one of its own. Use the entity it returns: a generated number and the audit fields are in
that one. A `Version()` field guards against lost updates, like JPA's `@Version`:
saving an entity another transaction changed since it was read raises `OptimisticLockingFailureError` (answer it with
409), and a broken constraint is a `DataIntegrityViolationError`. `CreatedBy()` and `LastModifiedBy()` record who
saved, from the `SecurityContext`, next to `CreatedDate()` and `LastModifiedDate()`.

Like JPA, a transaction writes what it changed of the entities it loaded, also without `save`: at its commit, or
earlier at a flush (`flush()`, `save`, or a query that needs the change). The audit fields are filled at that write,
in the same transaction as the data, so a rolled-back change leaves neither; the date is the moment of the flush, the
auditor the principal signed in on the thread that flushes. An entity that did not change is not written and keeps its
audit fields and version. A native `@query` that changes rows writes no entity, so it audits nothing.

```python
@transactional
def rename(self, workshop_id: str, title: str) -> None:
    workshop = self._workshops.find_by_id(workshop_id)
    workshop.title = title  # written at the commit, with LastModifiedBy and LastModifiedDate
```

`save_all` is one atomic operation, like Spring Data JPA's `saveAll`: without a running transaction it runs in one of
its own and saves every entity or none, also when a later one breaks a constraint. Unlike Spring Data JPA's `save`,
snakeboot's `save` writes the change at once (a flush, not a commit), so a broken constraint or a lost update is raised
at the call; `save_and_flush` and `flush()` say so explicitly, as `JpaRepository` does. A flush is never a commit: a
later rollback still undoes it.

`@query` takes native SQL, as `@Query(nativeQuery = true)` does, not JPQL: it names the table and its columns
(`tictactoe_game`, `join_deadline`), not the entity and its fields, and its parameters are `:named` after the method's
parameters. A result of the entity type is that entity; of a scalar type (`int`, `str`, ...) the first column; of any
other type an object made from the columns by name, such as `StatusCount` above. `modifying=True` marks a statement
that changes rows; it returns how many. The SQL is the database's own dialect, so a `@query` written for PostgreSQL
(`::text`, `<=>`) may not run on the SQLite of a test. The start checks the method (its parameters and return
annotation), not the SQL: a misspelt column fails when the query first runs.

```python
@query("SELECT * FROM tictactoe_game WHERE status = :status AND join_deadline < :deadline")
def find_expired(self, status: str, deadline: datetime) -> list[GameRecord]: ...
```

```python
class GameRecord:
    ...
    updated_by: Annotated[str | None, LastModifiedBy()] = None  # the principal of the call, or None
    version: Annotated[int | None, Version()] = None  # 1 for a new entity, one more per update
```

For a version column that is `NOT NULL`, as in a schema another tool made, declare `Annotated[int, Version()] = 0`:
a new entity still gets 1.

An entity also declares the constraints that keep its rows consistent, with the names the schema gives them, so that
`make_migration` and the schema checks of the tests find nothing to change in a schema that migrations made, an
existing one included. `UniqueConstraint` is JPA's `@UniqueConstraint`, over one column or more; an `Index` with
`unique=True` is a unique index, and with `where` a partial one, which holds only the rows of its condition (on
PostgreSQL a unique index is no unique constraint: declare the one the schema has). `ForeignKey` makes a column refer
to another entity's table, like `@JoinColumn` with `@ForeignKey`, and `on_delete` says what happens to the rows that
refer to a deleted one, like Hibernate's `@OnDelete`; without it the delete is a `DataIntegrityViolationError`.
`deferred=True` checks the key at the commit, as Django declares every foreign key on PostgreSQL. There are no
relationships: a repository loads the rows that refer to another, as in Spring Data JDBC. An `int` is an INTEGER;
`BigInt()` and `SmallInt()` make it a BIGINT or a SMALLINT, like Java's `long` and `short`. The schema checks compare
neither a foreign key's name nor a partial index's condition.

```python
@entity(
    "funding_deadline",
    indexes=(Index("funding_deadline_open_uniq", "funding_call_id", unique=True, where="closed_at IS NULL"),),
    unique_constraints=(UniqueConstraint("funding_deadline_call_stage_uniq", "funding_call_id", "stage"),),
)
@dataclass
class FundingDeadlineRecord:
    id: Annotated[int | None, Id(generated=True)]  # a BIGINT the database numbers
    funding_call_id: Annotated[int, BigInt(), ForeignKey("funding_call.id", on_delete="cascade")]
    stage: Annotated[int, SmallInt()]
    closed_at: datetime | None
```

A repository method whose last parameter is a `PageRequest` returns one page. On PostgreSQL a `Vector(384)` field
(extra `snakeboot[vector]`) holds an embedding for pgvector's similarity search in a `@query`.

**Migrations.** The schema comes from SQL scripts, like Flyway's: `V1__create_tictactoe_game.sql`,
`V2__add_a_winner.sql` in a `migrations` directory next to the entities. `python -m myapp migrate` runs the scripts the
database has not run, in version order, each in a transaction, remembering them with their checksum; a script that
changed after it ran stops it, and on PostgreSQL two processes never migrate at once. `python -m myapp make_migration
"add a winner"` writes the SQL the entities need as the next script, by letting Alembic compare them with the
database. A migration is plain SQL, so it stays valid when the persistence framework changes.

A database whose schema was made before its migrations (by another tool, an earlier version of the application, or
by hand) is baselined, like Flyway's `baseline-on-migrate` with `baseline-version`: `V1__...sql` holds that schema,
and `[database] baseline_version = 1` makes `migrate` record V1 as run, without running it, when it finds tables but
no history of migrations; the later migrations run as usual. A fresh database (a test, a new developer) has no
tables, so it runs V1 and gets the same schema; a database with a history is never baselined. Like Flyway, the history
keeps no checksum for a baselined script, so V1 may still be corrected for the fresh databases. Without the key,
`migrate` runs V1 there as before, and when V1 fails on those tables, its error names `baseline_version`.

**Migrations per database.** An application that runs on SQLite in one edition (a desktop, a demo) and on PostgreSQL
in another writes each migration whose SQL differs twice, like Flyway's `classpath:db/migration/{vendor}`: in
`migrations/postgresql/` and `migrations/sqlite/`, next to the shared ones in `migrations/` that every database runs.
`migrate` runs the shared migrations and those of its own database, in one order of versions; a version written both
for every database and for one stops it. The tests run SQLite's on their database in memory and PostgreSQL's in
`PostgreSQLContainer()`, each checked against the entities, and stop when the two databases do not reach the same
versions. `make_migration` writes into the directory of the database it compares with; on PostgreSQL it writes
SQLite's version too, from a database in memory that ran SQLite's migrations. A change SQLite cannot make in place
(another type of a column) still needs a hand there.

```text
games/migrations/
├── V1__create_games.sql                 every database
├── postgresql/V2__add_a_partial_index.sql
└── sqlite/V2__add_a_partial_index.sql
```

**A schema per bounded context.** `@entity("game", schema="game")` puts the table in the schema `game` of the
application's one `[database]`, like JPA's `@Table(schema = ...)`, so the entities of each bounded context keep their
tables apart; without `schema` a table is in the default schema, as before. A `ForeignKey` names a table in a schema
with it, as SQL does: `ForeignKey("game.game.id")`, also from another schema; `ForeignKey("game.id")` is a table of the
default schema. On PostgreSQL `make_migration` compares the default schema and the schemas the entities name, no
other, and writes `CREATE SCHEMA IF NOT EXISTS game;` before the first table of a new one. The history of the
migrations stays in the default schema, and a baseline counts the tables of the entities' schemas too. A schema
organises the tables; it isolates nothing: one connection and one database user reach every schema, so a context that
must not read another's tables, or that needs a user of its own, is an application of its own with its own
`[database]`.

SQLite has no schemas: there every table is in the one database, so the entities of different schemas need different
table names (snakeboot refuses two that share one), and a foreign key across schemas is a foreign key like
any other. A migration that names a schema (`CREATE SCHEMA`, `game.game`) runs on PostgreSQL only: an application with
schemas writes its migrations in `migrations/postgresql/`, and tests them in `PostgreSQLContainer()` or writes
SQLite's version in `migrations/sqlite/` too, which `make_migration` on PostgreSQL does.

**Moving an existing database to snakeboot.** An application that leaves another framework (Django, or snakeboot
before 0.8) keeps its schema and its data where they are: no export, no import.

1. `V1__...sql` is the schema as it is, from `pg_dump --schema-only --no-owner --no-privileges`: the application's own
   tables, not those of the framework it leaves (`django_migrations`, `auth_*`, `django_session`). Leave out psql's
   meta-commands, such as the `\restrict` lines newer versions of `pg_dump` write; its `SET` lines may stay, as
   `migrate` resets the session after every script.
2. The entities describe that schema with its own names: the table, every `Index` and `UniqueConstraint` by the name
   the schema has, a `ForeignKey` with its `on_delete` and `deferred=True` (Django declares every key that way),
   `BigInt()` where a column is a `bigint`. A generated key is a BIGINT, as Django's `BigAutoField` is; a key Django
   made `integer` shows as a change. `make_migration` against a database that ran V1 writes what the entities and the
   schema still disagree on, and the schema check of `PostgreSQLContainer` stops the tests on it, so both find
   nothing once the entities are right.
3. The production configuration sets `[database] baseline_version = 1`: the first `migrate` there records V1 and runs
   only what comes after it.
4. A `V1` from `pg_dump` holds PostgreSQL's own SQL (`GENERATED BY DEFAULT AS IDENTITY`, `::text` casts), which the
   SQLite of `@application_test` refuses, so the tests run with `@application_test(database=PostgreSQLContainer())`
   and `@application_module_test(..., database=PostgreSQLContainer())`. A `@web_test` runs no migrations, so it stays
   on SQLite.
5. Leave the old framework's tables in place until the move has proven itself: while the later migrations only add,
   the previous version still runs on the same database, and going back is deploying it again, without a restore.

**Transactions.** A use case declares its boundary; snakeboot chooses the technology, SQLAlchemy's session when the
application has `[database]`. Like Spring's default `Propagation.REQUIRED`, a `@transactional` call inside a running
transaction joins it: one physical transaction, one commit at the outermost call. An exception that leaves a joined
call marks the whole transaction rollback-only, also when a caller catches it: the outermost call then rolls everything
back and raises `UnexpectedRollbackError`, as Spring raises `UnexpectedRollbackException`. `after_commit` waits for
that commit and is dropped by a rollback.

```python
@service
class CancelRegistrationUseCase:
    @transactional
    def execute(self, request: CancelRegistrationRequestDTO) -> None:
        workshop = self._workshops.get(...)
        workshop.cancel_registration(...)
        self._workshops.save(workshop)
        self._events.publish_all(workshop.pull_events())
```

| Propagation | Inside a running transaction | Spring |
|---|---|---|
| `REQUIRED` (default) | joins it; a failure dooms the whole transaction | `REQUIRED` |
| `NESTED` | a savepoint: a failure undoes only this call's work, and the caller may go on | `NESTED` |
| `REQUIRES_NEW` | an independent transaction on a connection of its own, which commits by itself (PostgreSQL only) | `REQUIRES_NEW` |

```python
@transactional(propagation=Propagation.NESTED)  # its failure may be caught and survived
def reserve_optional_extra(self, ...) -> None: ...


@transactional(read_only=True, isolation=Isolation.REPEATABLE_READ)
def report(self) -> Report: ...


@transactional(no_rollback_for=(PaymentDeclinedError,))  # commits, then the error reaches the caller
def record_declined_payment(self, ...) -> None: ...
```

A savepoint is no commit: a `NESTED` call's work still rolls back with the outer transaction. SQLite cannot run a
second transaction beside a suspended one, so `REQUIRES_NEW` there raises `IllegalTransactionStateError`; test it on
PostgreSQL. Every exception rolls back, since Python has no checked exceptions to tell apart from Spring's
`RuntimeException`; `no_rollback_for` names the ones that do not. `read_only=True` refuses to write a changed entity
(`ReadOnlyTransactionError`, and PostgreSQL refuses any write); `isolation` applies to a transaction the call starts,
and a joined call that asks one is refused. There is no `timeout`.

`@transactional` wraps the Python method itself, so it also applies when another method of the same object calls it
through `self`. Spring's default proxies see only calls from outside the bean, and a `this.inner()` there runs without
the transactional behaviour; here `place_order()` below runs `save_order()` in a transaction, joined or started as its
propagation says, although `place_order()` itself is not transactional.

```python
@service
class OrderService:
    def place_order(self) -> None:
        self.save_order()

    @transactional
    def save_order(self) -> None: ...
```

`after_commit` and the listeners after the commit run once the transaction's session is closed: a repository call in
one runs in a transaction of its own, which commits by itself. A failing callback is logged, and the next one still
runs; the caller of the commit does not hear of it, since its work committed (unlike Spring's
`TransactionSynchronization.afterCommit`, whose runtime exception reaches it). So a committed transaction does not
prove that its side effects succeeded: what must happen belongs in an `@application_module_listener`, below, whose
publication is kept until it succeeds.

**Application events.** Listeners react to facts after the commit, so a rolled-back change never
reaches anyone, and a failing listener cannot undo a committed one.

```python
@component
class ParticipantNotificationListener:
    def __init__(self, notifications: NotificationPort) -> None:
        self._notifications = notifications

    @transactional_event_listener(WaitlistedParticipantPromoted)
    def notify_promoted(self, event: WaitlistedParticipantPromoted) -> None: ...
```

A `@transactional_event_listener` hears an event only when it was published while a transaction ran, as in Spring:
published outside one (no `@transactional` around it, or after a repository's own transaction ended) it is skipped,
also in an application without a database, unless it says `fallback_execution=True`, which delivers it at once.
`phase=` chooses when it runs, like Spring's `TransactionPhase`: `AFTER_COMMIT` (the default), `BEFORE_COMMIT` (inside
the transaction: its writes commit with it, its failure rolls it back), `AFTER_ROLLBACK` or `AFTER_COMPLETION`.

```python
@transactional_event_listener(OrderPlaced, phase=TransactionPhase.AFTER_ROLLBACK)
def report_failed_order(self, event: OrderPlaced) -> None: ...
```

A listener method sits on any component, as Spring finds an `@EventListener` on any bean: `@component` or `@service` on
the class is all it takes, and one on a class that is no component stops the start, since nobody would build it. The
older `@application_event_listener` on the class still works, and goes in a later minor release. A listener method
returns None: Spring publishes what a synchronous listener returns as a next event, snakeboot refuses a listener that
declares a return type, so a follow-up event is published explicitly:

```python
@component
class InvoiceOnOrderPlaced:
    def __init__(self, events: ApplicationEventPublisher) -> None:
        self._events = events

    @event_listener(OrderPlaced)
    def create_invoice(self, event: OrderPlaced) -> None:
        self._events.publish(InvoiceCreated(event.order_id))  # not: return InvoiceCreated(...)
```

A listener may inject any component, also a use case that publishes events of its own, as a listener between two
bounded contexts often does: the publisher depends on no listener. Like Spring's `EventListenerMethodProcessor`, the
start-up builds every listener once the container is built and registers it with the publisher, so a listener that
cannot be built stops the start, not the first event.

A `@transactional_event_listener` that fails, or a process that stops before it ran, loses the event. For what must
arrive, an `@application_module_listener` is Spring Modulith's `@ApplicationModuleListener`: it receives the event after
the commit, on a thread of its own, in a transaction of its own, so one module reacts to another without slowing it
down or rolling it back. With `[database]` the publisher's transaction also writes the publication into
`snakeboot_event_publication`, the transactional outbox, and the listener's transaction deletes it. A publication whose
listener failed, or whose process stopped first, is delivered again (after 30 seconds, then longer, ten times at most),
so the event arrives at least once and the listener must bear receiving it twice. Like a `@transactional_event_listener`, and Spring Modulith's listener, it hears only an event published while a transaction runs: outside one, and so in an application without a database, it is skipped, unless it says `fallback_execution=True`, which hands the event over at once, kept in no registry. What keeps failing waits in the
table, with its last failure, for a person; the gauge `snakeboot_event_publications_incomplete` shows how many wait.
The event is kept as JSON, so it is a dataclass or a Pydantic model; another type stops the start. The table belongs
to the schema once the application has an `@application_module_listener`, as Spring Modulith's `event_publication`
comes with its starter: `make_migration` then writes it into the application's migrations, and the tests check that
they build it; an application without one needs no such table. The optional table `[events]` sets the timing,
like Spring Modulith's `spring.modulith.events.*`; without it, the values below hold.

```toml
[events]
resubmit_every = 30      # seconds, or an ISO 8601 duration: how often the registry is asked what is due
in_flight = "PT5M"       # longer than the slowest listener: a delivery not done by then was lost
retry_after = 30         # after a failure, times the tries so far: 30 s, 1 min, 1.5 min, ...
max_attempts = 10        # then the publication waits in the table for a person
```

```python
@component
class InvoiceOnOrderPlaced:
    @application_module_listener(OrderPlaced)
    def create_invoice(self, event: OrderPlaced) -> None: ...
```

**Externalized events.** An event that other services need goes to the broker as well, like Spring Modulith's
`@Externalized`: `@externalized("exchange::routing-key")` on its class. With `[rabbitmq]`, an
`@application_module_listener` of snakeboot's own (`EventExternalizer`) sends every such event as JSON to the topic
exchange, once the publisher's transaction committed. With `[database]` the publication waits in the outbox until the
broker confirmed the message, so the event reaches RabbitMQ at least once, also when the broker was down: no service
reads another's database, and no service exports one. The message id is the publication's, the same each time it is
sent again, so a receiver recognises a duplicate. The listeners of the application hear the event as before. The class
belongs to the component scan and is a dataclass or a Pydantic model; another stops the start, and so does an
`@externalized` event in an application without `[rabbitmq]`, which nothing would send. Unlike Spring Modulith, an event
published outside a transaction is sent at once instead of not at all (kept in no outbox), so an application without
a database sends too.

```python
@externalized("auctions::auction.closed")
@dataclass(frozen=True)
class AuctionClosed:
    auction_id: UUID
    winning_bid: Decimal
```

**REST controllers.** Singleton classes with constructor injection. `ControllerScan` finds them in the modules of
the component scan, the same modules that fill the container, and `snakeboot.fastapi_web` publishes their routes.
A controller sees no request: an endpoint takes what the call carries (path and query parameters, a body as a
Pydantic model) and returns the body, whose type is its return annotation; `status=` sets the status of the answer,
like `@ResponseStatus`. A call that does not fit (a missing field, a wrong type, a body that is no JSON) is an
`InvalidRequestError`. Without an advice for it the API answers 400 Bad Request, as Spring MVC answers a failed
`@Valid @RequestBody`, with `{"code": "invalid_request", "detail": "body.title: Field required"}`, and the OpenAPI
document says so; an advice answers it like any error, as with Spring's `MethodArgumentNotValidException`, with
another status (FastAPI's own convention is 422) or body. Two endpoints for the same URL, two answers for one error,
or a method that takes `request` stop the start-up.

```python
@rest_controller("/workshops", tags=["workshops"])
class WorkshopRestController:
    def __init__(self, enrollment: EnrollmentFacadePort) -> None:
        self._enrollment = enrollment

    @route.get("/{workshop_id}")
    def get_workshop(self, workshop_id: str) -> WorkshopViewDTO: ...

    @route.post("", status=201)
    def create_workshop(self, body: NewWorkshopDTO) -> WorkshopViewDTO: ...


@rest_controller_advice
class EnrollmentRestErrorAdvice:
    @exception_handler(WorkshopNotFoundError, status=404)
    def answer_not_found(self, error: Exception) -> dict[str, str]:
        return error_answer(error)  # {"code": "workshop_not_found", "detail": "..."}

    @exception_handler(InvalidRequestError, status=422)  # optional: without it, 400 with the same body
    def answer_invalid_request(self, error: Exception) -> dict[str, str]:
        return error_answer(error)  # {"code": "invalid_request", "detail": "body.title: Field required"}
```

**Server-sent events.** An endpoint that returns `ServerSentEvents` streams, like one that returns Spring's
`SseEmitter`: it is served as `text/event-stream`, uncached and unbuffered, and a watching client holds no thread.
`ServerSentEvents.watching` covers what most streams do: it reads a value once in the call (so an unknown id answers
404 as usual), then every `every`, and sends it whenever it changed, until `until` holds. A silence of 15 seconds gets
a comment that keeps proxies open, and a stream ends after 30 minutes, when the browser's `EventSource` reconnects.
Each read runs on the server's thread pool, in a transaction of its own.

```python
@route.get("/games/{game_id}/events")
def watch_game(self, game_id: str) -> ServerSentEvents:
    return ServerSentEvents.watching(
        lambda: self._get_game.execute(GetGameRequestDTO(game_id=game_id)),
        every=timedelta(milliseconds=500),
        until=lambda game: game.status in FINAL_STATUSES,
        as_event=lambda game: ServerSentEvent(game, event="game", id=str(game.version)),  # data as JSON
    )
```

**Files.** A parameter of type `UploadedFile` takes a file from a `multipart/form-data` form, like Spring's
`MultipartFile`: the part of the same name fills it, with its `filename`, `content_type`, `size` and `content` (the
bytes), and the endpoint's other parameters outside the path are fields of the same form. A `list[UploadedFile]`
takes every file of one name, and a `list[str]` every field of one name, as a browser uploads a folder with the
relative path of each file. The server keeps an upload of more than 64 KiB in a temporary file, which it removes after
the call: `open()` reads a file as a stream, like `getInputStream()`, and `transfer_to(path)` copies it, like
`transferTo`, so a campaign of a thousand files never fills the memory; `content` reads one into memory. A file larger
than `[server] max_upload_size` (a number of bytes, "20MB" or "20MiB"; 1 MiB without it, as Spring Boot's
`max-file-size`) never reaches the endpoint: it is an `UploadTooLargeError`, which an advice answers like any error,
and without one 413 `{"code": "upload_too_large", "detail": "..."}`. So is a form larger than `max_request_size`, before
its body is read when it says its size; a form of more than `max_upload_parts` files and fields is an invalid request.
Swagger UI shows the form with a file picker; a test sends it with
`client.post(url, files={"document": ("form.pdf", content, "application/pdf")}, data={"title": "..."})`, and several
files of one name as a list of `("files", (...))` pairs.

An endpoint that returns a `FileDownload` answers with a file, like `ResponseEntity<Resource>`: its bytes, its media
type as `Content-Type`, and `Content-Disposition: attachment` (`inline=True` shows it in the browser) with the file
name, in UTF-8 in `filename*` when it has accents and as near as ASCII gets in `filename`, as RFC 6266 advises.
`produces` on the route names the media type in the OpenAPI document, like `@GetMapping(produces = ...)`. An upload
on a GET or DELETE, an optional file, or `produces` on an endpoint that answers JSON stops the start.

```python
@route.post("/{call_id}/application-forms", status=201)
def upload_application_form(self, call_id: str, document: UploadedFile, title: str) -> ApplicationFormDTO:
    return self._forms.store(call_id, title, document.filename, document.content)


@route.post("/campaigns", status=201)
def import_campaign(self, files: list[UploadedFile], relative_paths: list[str]) -> CampaignDTO:
    for file, path in zip(files, relative_paths, strict=True):
        file.transfer_to(self._spool / path)  # a stream at a time
    ...


@route.get("/{proposal_id}/document", produces=WORD)  # "application/vnd.openxmlformats-...document"
def download_proposal(self, proposal_id: str) -> FileDownload:
    proposal = self._proposals.render(proposal_id)
    return FileDownload(proposal.content, WORD, filename=f"{proposal.title}.docx")  # "Begroting café.docx"
```

**Authentication.** An adapter that extends `BearerAuthentication` is a component of the container, like a
`SecurityFilterChain` bean: its constructor receives sections and ports by type. With one in the component scan, every
endpoint needs `Authorization: Bearer <token>`, the OpenAPI document says so, and a parameter of type `Principal`
receives whom the token belongs to, like `@AuthenticationPrincipal`. `/health` stays open; an endpoint opts out with
`public=True`. A refused token answers 401 `{"detail": "Unauthorized"}`. `authenticate` returns the caller's id, or a
`Principal` with the roles the token grants; `@roles_allowed` on an endpoint or a whole controller lets in only a caller
with one of its roles, like `@RolesAllowed`, and answers anybody else 403 `{"detail": "Forbidden"}`. While an endpoint
runs, its caller is signed in to the `SecurityContext`, like Spring's `SecurityContextHolder`.

`@roles_allowed` protects HTTP endpoints, not methods: the binding checks it when it dispatches a request, and nothing
checks a direct call of a service, a command or a listener. Spring checks a service method only with method security
switched on (`@EnableMethodSecurity(jsr250Enabled = true)`), and snakeboot has none, so `@roles_allowed` on a class
that is no `@rest_controller`, or on a controller method that is no `@route`, stops the start instead of looking like
protection. A use case that must check who calls it reads `SecurityContext.current()` itself.

```python
class KeycloakTokens(BearerAuthentication):
    def __init__(self, properties: SecurityProperties) -> None:
        self._properties = properties

    @override
    def authenticate(self, token: str) -> str | None: ...  # the subject of a valid token, or None for 401


# in a controller
@route.post("/{workshop_id}/registrations", status=201)
def register(self, workshop_id: str, participant: Principal) -> RegistrationDTO:
    return self._enrollment.register(workshop_id, participant_id=participant.name)


@route.delete("/{workshop_id}", status=204)
@roles_allowed("organizer")
def cancel(self, workshop_id: str) -> None: ...
```

**Tokens of an authorization server.** For the JWT access tokens of Keycloak or another OAuth2 server, extend
`JwtBearerAuthentication` (extra `snakeboot[oauth2]`) and add the table `[oauth2]` (`issuer_uri`, `jwks_uri`,
`audience`), like Spring Boot's resource server. It fetches the issuer's public keys and caches them, and accepts a
token only when the signature, the issuer, the audience and the expiry are right; its `sub` is the principal, and
its roles are Keycloak's realm roles, its client roles for the audience, and a plain `roles` claim (override
`roles_of` for another authorization server).

**Sign-in sessions.** A frontend in a browser keeps no token where a script can read it: with the table
`[server.session]` a person signs in once and stays signed in through a cookie, like Spring Session with Spring
Security. An endpoint takes the browser's `Session` as a parameter, like Spring MVC's `HttpSession`, and
`session.sign_in(principal)` signs a principal in under a new session id, against session fixation; every later call
of the browser is made by that principal, as with a bearer token, its `@roles_allowed` included, until
`session.sign_out()` or the timeout. A `Redirect` sends the browser on, after an e-mailed link or the callback of an
identity provider. A few attributes travel with the session, signed in or not (`get`, `set`, `remove`), such as the
state of a sign-in under way. An endpoint that takes a `Session` without the table stops the start.

```python
@route.post("/sign-in", public=True, status=204)
def sign_in(self, body: SignInDTO, session: Session) -> None:
    session.sign_in(self._accounts.verify(body.email, body.password))  # a Principal, with its roles


@route.get("/sign-in/link", public=True)
def follow_link(self, token: str, session: Session) -> Redirect:
    session.sign_in(self._links.verify(token))
    return Redirect("/")  # 302 Found; Redirect("/", status=303) after a form's POST
```

```toml
[server.session]              # every key optional
timeout = "P30D"              # after the last call, sliding; 30 minutes without it
absolute_timeout = "P90D"     # after the sign-in, however active; none without it
cookie_name = "SESSION"
secure = true                 # HTTPS only; false for a trial over plain HTTP
same_site = "lax"             # or "strict"
```

The session cookie is `HttpOnly`; the server keeps the session, with `[database]` in the table `snakeboot_session`,
which then belongs to the schema (`make_migration` writes it), so a session outlives a restart and every process sees
it, and in the memory of the process without one. The store keeps a session by the SHA-256 of its id, never the id. An
unsafe call (POST, PUT, PATCH, DELETE) of a session carries its CSRF token, like Spring Security's
`CookieCsrfTokenRepository`: the page's script reads the cookie `XSRF-TOKEN` and sends it back in the header
`X-XSRF-TOKEN` (axios and Angular do it by themselves); without it the call is refused with 403
`{"code": "invalid_csrf_token", ...}`. An unsafe call from a page of another origin (its `Origin`, or
`Sec-Fetch-Site: cross-site`) is refused with 403 `{"code": "cross_origin_request", ...}`, a sign-in included; the
origins of `[cors]` count as the application's own. The check compares `Origin` with the call's `Host`, so a proxy in
front passes the `Host` on, as Traefik does and nginx with `proxy_set_header Host $host`. Both are errors an advice may answer. A call with a bearer token
needs neither, where the API takes bearer tokens: a page of another site cannot make a browser send one. A session
slides on at most once a minute, so a busy browser writes no row per call.

**Static resources and security headers.** The files of `static/` in the application package answer where no route
does, like Spring Boot's static resources: a frontend built into it is served by the same origin as its API, so it
needs no CORS. With a `static/index.html`, `/` answers it, and so does every other path outside `/api`, `/health` and
`/metrics` whose last segment names no file (`/campaigns/42`): the routes of a single-page frontend. Every file has
its `ETag`, so a browser asks whether it changed; the files of `static/assets/`, which a bundler such as Vite names by
their content, are kept for a year.

Every answer carries Spring Security's default headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
and `Cache-Control: no-store` where the answer names no caching of its own (the API's), so no browser or proxy keeps
what an endpoint answered. `[server.headers]` adds what only the application can say:

```toml
[server.headers]
content_security_policy = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
frame_options = "SAMEORIGIN"                   # DENY without it
hsts = "max-age=31536000; includeSubDomains"   # behind a proxy that speaks TLS
referrer_policy = "same-origin"
```

The policy goes on every answer but Swagger UI's page, whose scripts come from a CDN. The health answers the platform's
probes whatever host name they use (the container's address, `localhost`), as Spring Boot filters no hosts; every
other path answers only the names of `[server] allowed_hosts`.

**What runs beside the requests.** When `serve` starts the server, and in each of its processes, every `Lifecycle`
component starts, like a `SmartLifecycle` bean, and
`ApplicationReadyEvent` goes to the event listeners. Commands and tests start nothing. `python -m myapp run_lifecycle`
runs the same lifecycle without a web server, until SIGTERM: a process that only listens and schedules, like Spring
Boot without the web starter.

**Commands.** A subclass of `CommandLineRunner` that names its command is a command of the application: a
component whose constructor receives use cases and ports, with arguments declared as with
argparse in a classmethod, because they are parsed before the command is built: `--help` answers at once, even when
the command depends on a server that is down. `python -m myapp self_play --games 20` runs it; `python -m myapp help`
lists the application's commands and snakeboot's own (`serve`, `run_lifecycle`, `migrate`, `make_migration`). A
`CommandLineError` stops the command with its message and exit status 1; two commands of one name stop the start.

The name is Spring Boot's, the behaviour is closer to a Spring Shell command: the first argument chooses the one
command that runs, and `python -m myapp serve` runs the server, not every other command. Spring Boot runs every
`CommandLineRunner` bean at each start, which is where Spring applications put their initialisation; in snakeboot that
belongs in a `Lifecycle` component, which `serve` and `run_lifecycle` start, or in a listener of
`ApplicationReadyEvent`:

```python
@component
class WarmUpCache:
    @event_listener(ApplicationReadyEvent)
    def warm_up(self, event: ApplicationReadyEvent) -> None: ...  # at every start of the server
```

```python
class SelfPlayCommand(CommandLineRunner, command="self_play"):
    """Lets the AI levels play each other and prints how strong each one is."""

    def __init__(self, self_play: SelfPlayUseCase) -> None:
        self._self_play = self_play

    @classmethod
    @override
    def add_arguments(cls, parser: ArgumentParser) -> None:
        parser.add_argument("--games", type=int, default=20, help="Games per pairing.")

    @override
    def run(self, arguments: Namespace) -> None:
        print(self._self_play.execute(SelfPlayRequestDTO(games=arguments.games)))
```

**Scheduled methods.** `@scheduled` on a method of a component runs it periodically, like `@Scheduled`: with a fixed
rate or a fixed delay, on one thread. A method that raises is logged and runs again at its next turn. A fixed rate
keeps to the schedule of its first run, as Spring's `ThreadPoolTaskScheduler` does: when a run, or another method on
the one thread, takes longer than the period, the turns it delayed run back to back once the thread is free (every
10 seconds, a first run of 25 seconds and short runs after it start at 0, 25, 26, 30, ...). It is no promise of
punctuality.
`[scheduling] auto_startup = false` keeps a process from running them. Every replica runs its own scheduler;
`@scheduler_lock`, like ShedLock's `@SchedulerLock`, lets the replica that takes the lock run a turn and the others
skip it. The lock is a row of `snakeboot_scheduler_lock` in the database, held for at most `at_most_for` (the lock of
a process that died frees itself) and at least `at_least_for`. Like ShedLock's `shedlock`, the table belongs to the
schema once a method has `@scheduler_lock`: `make_migration` then writes it, and an application without one needs
none.

```python
@scheduled(fixed_rate=timedelta(hours=1))
@scheduler_lock("hourly-report", at_most_for=timedelta(minutes=50), at_least_for=timedelta(minutes=5))
def send_hourly_report(self) -> None: ...
```

**RabbitMQ.** With the table `[rabbitmq]` (extra `snakeboot[rabbitmq]`, through pika), `@rabbit_listener` makes a
method of a component consume a queue, like `@RabbitListener` with `@QueueBinding`: the durable topic exchange, the
queue and the binding are declared at start-up, the JSON body becomes the pydantic model, `dict` or `bytes` the method
takes, and each listener has a thread and a connection of its own. Returning acknowledges the message;
`RejectAndDontRequeueError` or an unreadable body refuses it for good at once; another failure, such as a database
that is down, is tried again as `[rabbitmq.listener.retry]` says, like `spring.rabbitmq.listener.simple.retry.*`
(without the table three times, a second apart), then refused. RabbitMQ drops a refused message, unless the listener
has `dead_letter=True`: then it moves to the durable queue `<queue>.dead-letter`, as Spring's
`RejectAndDontRequeueRecoverer` does with a queue's `x-dead-letter-exchange`, to be looked at or moved back by hand,
with RabbitMQ's `x-death` header saying where and why. The `RabbitTemplate` sends persistent JSON, confirmed by the
broker. `[rabbitmq.listener] auto_startup = false` keeps a process from consuming. `routing_key` may be a tuple, as
`@QueueBinding(key = {...})` takes several keys: the queue is bound once for each, and the one method takes whatever
any of them matches, telling the messages apart by their body. A key left out later stays bound, as with Spring's
`RabbitAdmin`, which only adds: unbind it on the broker. `concurrency=4` gives the queue four consumers, like
Spring's `concurrency`: each takes one message at a time on a thread and connection of its own, so four slow messages
are handled side by side and the method is called from several threads at once. The table
`[rabbitmq.listener.concurrency]` sets it per queue for one installation, over what the code says; a queue named there
that no listener consumes stops the start-up.

```python
@component
class GameStartedListener:
    @rabbit_listener(
        queue="tictactoe.game-started",
        exchange="games",
        routing_key="game.tictactoe.started",
        dead_letter=True,  # what it refuses is kept in tictactoe.game-started.dead-letter
    )
    def on_game_started(self, message: GameStartedMessage) -> None: ...  # a pydantic model
```

```toml
[rabbitmq.listener.retry]   # optional, all four keys
max_attempts = 6            # then the message is refused for good
initial_interval = 2        # seconds, or "PT2S"; then 4, 8, 16 and 30 s: a database may be down for a minute
multiplier = 2
max_interval = 30

[rabbitmq.listener.concurrency]   # optional: consumers per queue, over the listener's own concurrency
"tictactoe.game-started" = 4
```

The listener holds the message while the method works on it and while it waits between two attempts (prefetch 1),
so the messages behind it wait too, and its connection keeps answering the broker's heartbeats all the while: the
method runs on a thread of its own, with the listener's trace, while the listener's thread answers the broker. So a
method may take minutes, as one that waits for a language model does, without RabbitMQ closing the connection and
handing the message to another consumer meanwhile. RabbitMQ's own `consumer_timeout` (30 minutes by default) still
holds: a method that may take longer needs a longer one on the broker. Before any listener consumes, the start-up declares every exchange, queue
and binding, and a declaration RabbitMQ refuses stops it (`AmqpDeclarationError`). RabbitMQ does not change the
arguments of a queue that exists, so turning `dead_letter` on, or off, for a queue that is there already stops the
start-up with RabbitMQ's `PRECONDITION_FAILED` and two ways to migrate the queue:

* Delete it while it is empty, and start the new version, which declares it anew: `rabbitmqctl delete_queue
  tictactoe.game-started --if-empty`, or the management UI. A message sent in between reaches no queue, so do it while
  the senders are quiet.
* Or keep it, leave `dead_letter` out, and give it the dead-letter queue through a policy, which RabbitMQ applies to
  a queue that exists; declare `tictactoe.game-started.dead-letter` too (the refused start-up did). A queue follows one
  policy, the one with the highest priority, so add these keys to a policy that applies already.

```bash
rabbitmqctl set_policy tictactoe.game-started.dead-letter '^tictactoe\.game-started$' \
  '{"dead-letter-exchange": "", "dead-letter-routing-key": "tictactoe.game-started.dead-letter"}' --apply-to queues
```

**Streams: projections from the history of events.** A queue forgets a message once a listener took it; a
RabbitMQ stream keeps every message, like a Kafka topic, and every consumer reads it at its own pace.
`@rabbit_stream_listener` reads one: the first time from its start, so a new service builds its projection of another
service's events from their whole history, and from then on in real time. The method claims a message's offset and
handles the message in one transaction: with `[database]` in `snakeboot_stream_offset` (which `make_migration` writes
once the application has a stream listener), so after a restart it reads on from the next message, without a gap and
without handling one twice. Every process of the service (`workers`, replicas) reads the stream, but the claim locks
the method's offset, so one of them handles each message. Without a database the offset lives in memory: each process
rebuilds its in-memory projection from the start at every start. The offset belongs to the method, by its name:
renaming it reads the stream again.

```python
@component
class BidStatistics:  # the projection an AI component predicts from
    def __init__(self, bids: BidRecords) -> None: ...

    @rabbit_stream_listener(stream="auctions.history", exchange="auctions", routing_key="auction.#")
    def on_auction_event(self, message: AuctionEvent) -> None: ...
```

The start-up declares the exchange, the stream (a durable queue of type `stream`) and the binding; a stream declared
already, with a retention of its own (`x-max-age`), is taken as it is. A stream keeps only what reached it: declare it
before the events it needs (start the consumer once, or put it in RabbitMQ's definitions), and limit it with a policy
or an argument (`max-age`, `max-length-bytes`) or it is kept for ever. Several services may read one stream: it holds
what the bindings of all of them route to it, and each method handles only what its own routing keys match (one, or
a tuple of several, each bound to the stream).
`RejectAndDontRequeueError`, or a body that cannot be converted, skips a message for good. Another failure is tried
again as `[rabbitmq.listener.retry]` says; then the method stops reading and reads on from the same message after a
while, so a projection never misses one. When RabbitMQ stops a method reading, as when the stream is deleted, it
subscribes again. `[rabbitmq.listener] auto_startup = false` keeps a process from reading.

A stream that is deleted and declared anew counts its offsets from 0 again, so the offset a method saved is one of a
stream that is gone, as a committed offset beyond the end of a Kafka topic is. The method finds that out and reads the
new stream from its start, like Kafka's `auto.offset.reset=earliest`, with a warning in the log. With its offset it
saves a fingerprint of the message (its body and message id), and when it reads on it first asks RabbitMQ for that
message again: another message at that offset, or a stream that ends before it, is another stream. Of the processes
of a service one starts over, and a message of the old stream a process still had in hand moves nothing. What the
method built from the old stream stays in its projection: empty that yourself when the new stream does not continue
the old one. One case goes unnoticed: a new stream that holds the very same message, without a message id, at the
very same offset. A retention that removed messages the method had not handled yet is a warning too, and the method
reads on from the oldest message left. In a test, the `InProcessRabbitTemplate` hands every message the exchange routes
to a stream to its stream listeners, with the next offset of that stream; one that fails stalls, as on RabbitMQ, and
one whose offset an earlier test left in the database starts over, as its stream is a new one.

**Health and metrics.** Like Spring Boot's actuator, the server answers beside the API, without a token:
`/health/liveness` is UP while the process answers (Kubernetes's livenessProbe); `/health` and `/health/readiness`
check every `HealthIndicator` and answer 503 when one part is DOWN (the readinessProbe). The bindings bring the checks
of the database, Redis and RabbitMQ; an adapter that extends `HealthIndicator` adds its own. `/metrics` answers
Prometheus with every meter of the `MeterRegistry`, which times every call as `http_server_requests_seconds` by
method, route and status; an adapter injects it for counters, timers and gauges of its own. The metrics are those of
one process: scale with replicas of one worker.

```python
class PaymentGatewayHealthIndicator(HealthIndicator):
    @override
    def check(self) -> None:
        self._gateway.ping()  # raises when the gateway is down


self._meters.counter("games_started", "Games started", tags={"game": "tictactoe"}).increment()
```

**Traces and logs.** Every call runs in a span of the caller's trace when it sends a W3C `traceparent`, or of a new
trace; so does every message a `@rabbit_listener` receives, every scheduled run, and every
`@application_module_listener`. The `RabbitTemplate` sends the `traceparent` along, and every log line carries the trace
id, so one request can be followed through every service. `[logging] format = "ecs"` writes every line as JSON in the
Elastic Common Schema, for Loki or Elasticsearch, like Spring Boot's structured logging.

**CORS.** With `[cors]`, the pages of the origins it names may call the API from a browser, like a `CorsRegistry`;
without it, none of another origin may. `*` with `allow_credentials = true` stops the start, as in Spring.

```toml
[cors]
allowed_origins = ["https://games.example.com"]
allowed_methods = ["GET", "POST", "PUT", "PATCH", "DELETE"]
allowed_headers = ["Authorization", "Content-Type"]
allow_credentials = false
```

**A cache.** An adapter asks for `Cache` by type: values JSON can hold, kept by key for a while. With `[cache]
redis_url = "redis://redis:6379/1"` (extra `snakeboot[cache]`) it is Redis; a test gives an `InMemoryCache`.

```python
self._cache.put(question, {"text": answer, "sources": sources}, time_to_live=timedelta(hours=1))
```

**Tests.** `@application_test` is `@SpringBootTest`: every test it marks gets the started application and the
components it asks for by type. A test component replaces a component in every test, like a `@TestComponent` with
`@Primary`; a `MockComponent` replaces one for a single test, like `@MockitoBean`.

Tests that ask the same application (the same profile, properties, database, slice, mocks, spies and test
components) share one start of it, like Spring's test context cache; the run keeps at most 32. Between two tests
snakeboot resets what it made for the test: the database is again what the migrations built, the cache and the
published events are empty, every mock and spy forgets its answers and its calls, and every test component is built
anew. What a component of the application itself keeps in memory, it cannot reset: a test that changes such a thing
is marked `@dirties_application`, like `@DirtiesContext`, and the next test starts the application anew.

```python
# tests/doubles/fixed_clock.py
@test_component(replaces=ClockPort)  # found in the source; built anew for every test
class FixedClock(ClockPort):
    def __init__(self) -> None:
        self._time = FIXED_TIME  # stands still until a test moves it on

    def advance(self, duration: timedelta) -> None: ...


# tests/test_orders.py
@application_test
class TestOrders:
    client: Autowired[RestClient]  # @Autowired: calls the REST API in this process
    clock: Autowired[FixedClock]  # a test component, by its own type
    payments: MockComponent[PaymentPort]  # @MockitoBean; SpyComponent[...] is @MockitoSpyBean

    def test_an_order_waits_while_the_payments_are_down(self) -> None:
        when(self.payments.charge).then_raise(ConnectionError("down"))

        response = self.client.post(
            "/api/orders", json={"item": "book"}, headers=signed_in_as("ann", roles={"customer"})
        )

        assert response.json()["status"] == "WAITING"
        verify(self.payments.charge).called_once_with("book")
```

There is nothing to configure: no conftest.py, no fixtures. pytest loads snakeboot's plugin by itself, and the plugin
reads the project's source, as Spring Boot searches for the `@SpringBootConfiguration`: the one `@application_root` is
the application, every `@test_component` a test component. `@application_test(application=...)` names the application
where the source holds more than one. On a function, the parameters are filled instead of fields, and its other
parameters stay pytest's fixtures. Every test gets an application of its own, with fresh test components and mocks,
so nothing needs to be emptied between tests, where Spring keeps one context.

* `signed_in_as("ann", roles={"customer"})` are the headers of a call by ann, like spring-security-test's `jwt()`: the
  application of a test accepts them next to its own tokens or sessions, and its own `@roles_allowed` decide. Keycloak
  never runs. A test of the sign-in itself calls its endpoint: the client keeps the cookies, as a browser does, and
  sends `X-XSRF-TOKEN` with the value of `client.cookies["XSRF-TOKEN"]`; with secure cookies it calls over `https://`.
* `when(...)` and `verify(...)` are Mockito's, in the types of the port: `then_return("no")` where the port returns a
  `bool`, or `called_once_with` with an argument of the wrong type, is refused by the type checker.
* `@application_test(profile="test", properties={"scheduling.auto_startup": False})` activates a profile, like
  `@ActiveProfiles`, and sets properties that win over the files and the environment, like
  `@SpringBootTest(properties = ...)`.
* An unknown type, a test component without a constructor without arguments or two test components for one component
  stop the test before it runs.

A test component nested in a test class holds for that class only, like a static nested `@TestConfiguration`: a
hand-written fake for a few tests, where the project's own test component, or the application's component, holds for
the others. A class nested in it sees it too, as a JUnit `@Nested` class does, and for one component the innermost
wins. Beside a `MockComponent` of the same component in the same class, it stops the test.

```python
@application_test
class TestWithARepositoryThatLosesTheUpdate:
    @test_component(replaces=AuctionRepositoryPort)  # for the tests of this class only
    class RepositoryThatLosesTheUpdate:
        def get(self, auction_id: AuctionId) -> Auction:
            return an_auction()

        def save(self, auction: Auction) -> None:
            raise AuctionChangedMeanwhileError("Another bid came in meanwhile.")

    client: Autowired[RestClient]

    def test_a_lost_update_answers_409(self) -> None:
        response = self.client.post(f"/api/auctions/{AUCTION}/bids", json={"amount": 120}, headers=signed_in_as(...))

        assert response.status_code == 409
```

The infrastructure of a test is snakeboot's own, so nothing outside the test runs:

* **The database** is a fresh SQLite in memory, built by the application's own migrations, as
  `@AutoConfigureTestDatabase` puts an embedded database under Flyway: the scripts `migrate` runs, all of them, also in a module slice (a web slice runs none, below).
  They run once per process, and every test gets a copy of the result. First the migrated schema is compared with the
  entities, like Hibernate's `ddl-auto=validate`: a table, column, NOT NULL or index the migrations lack stops the
  tests, with the SQL `make_migration` would still write. SQLite takes the type names of a migration as they come and
  does not show every unique constraint or foreign key, so those are compared on PostgreSQL; its foreign keys are on,
  so a delete cascades or is refused as in production. An application without migrations gets the tables of its
  entities.
* What SQLite cannot run or show (a migration in PostgreSQL's own SQL, a `Vector`'s similarity search, `@lock`,
  PostgreSQL's own SQL in an `@query`) runs on PostgreSQL, in a container, like Testcontainers' `PostgreSQLContainer`
  with `@ServiceConnection`: `@application_test(database=PostgreSQLContainer("pgvector/pgvector:pg17"))`. A migration
  that SQLite rejects stops the tests on SQLite with its name. On PostgreSQL the migrations build the schema once per
  process too, and every test gets a copy of it (`CREATE DATABASE ... TEMPLATE`, a tenth of a second); the comparison
  with the entities includes the types, the unique constraints and the foreign keys. It needs Docker and
  `snakeboot[testcontainers]`.
* **The events**: `Autowired[PublishedEvents]` holds every event the application published during the test, like
  Spring's `ApplicationEvents` and Spring Modulith's `PublishedEvents`: `[closed] = events.of_type(AuctionClosed)`.
* **The broker**: with `[rabbitmq]`, the `RabbitTemplate` is an `InProcessRabbitTemplate`, like Spring AMQP's
  `TestRabbitTemplate`. It keeps every message in `sent` and hands it, as the same JSON, to the application's own
  `@rabbit_listener` methods whose queue a topic exchange would route it to, once the sender's transaction committed;
  what a listener refuses lands in `refused` after one attempt, without the retries, and never fails the sender.
  What a listener with `dead_letter=True` refuses is in `dead_lettered` too, as its dead-letter queue would keep it.
* **The cache** is an `InMemoryCache`; the `@application_module_listener` methods run on the caller's thread, so what
  they did is there when the call that published returns.

`@SpringBootTest` alone replaces none of this: it starts the application with its own database, broker and executor,
unless a test asks otherwise. So know what a test of snakeboot shows, and what it does not:

| | The application | `@application_test` |
|---|---|---|
| Database | PostgreSQL, or the SQLite file of `[database]` | a fresh SQLite in memory, or `PostgreSQLContainer()` |
| Between two tests | | the database again as the migrations built it (copied back, not a rolled-back transaction) |
| Cache | Redis | `InMemoryCache`, emptied |
| Broker | RabbitMQ | `InProcessRabbitTemplate`, emptied: delivered after the commit, in the sender's thread |
| `@application_module_listener` | a thread pool, after the commit | the caller's thread, after the commit (`SyncTaskExecutor`) |
| Callers | tokens of the `BearerAuthentication`, or sessions | those, and `signed_in_as(...)` |
| Components | built once | built once per kept application; test components and mocks per test |

A test passes deterministically where production runs concurrently. It does not show that two requests may run at
once, that the locks hold, that a listener on its own thread finds what it needs, or that a broker delivers in time.
A test like this one passes, while in production the invoice may not exist yet when the order is read, since the
listener runs on another thread:

```python
@application_test
def test_an_order_has_its_invoice(client: Autowired[RestClient]) -> None:
    order = client.post("/api/orders", json={"item": "book"}).json()  # an @application_module_listener invoices

    assert client.get(f"/api/orders/{order['id']}").json()["invoice"] is not None  # true here: same thread
```

What depends on threads, locks or the database's own behaviour needs a test on the real thing: PostgreSQL in a
container for locks, isolation and `REQUIRES_NEW`, and a test that starts its own threads (`eventually(...)` waits for
what they do) or an integration test against a deployed broker. snakeboot does not yet start RabbitMQ or Redis in a
container (issue #6), nor run the module listeners on their own threads in an `@application_test`.

Unlike a Spring test marked `@Transactional`, a test runs in no transaction of its own that rolls back at its end:
every call commits, as in production, and snakeboot copies the database back between tests. So a test sees what was
committed, also across threads and HTTP calls. A component of the application that keeps state in memory keeps it
from one test to the next, as the application is shared; mark such a test `@dirties_application`.

```python
@application_test(database=PostgreSQLContainer())
def test_an_auction_closes_with_its_winner(
    client: Autowired[RestClient], events: Autowired[PublishedEvents], rabbit: Autowired[InProcessRabbitTemplate]
) -> None:
    close(client, auction_id)

    [closed] = events.of_type(AuctionClosed)
    assert closed.winner == "bob"
    assert rabbit.sent[0].json() == {"auction_id": auction_id, "recipient": "bob"}
```

A slice starts part of the application, as Spring Boot's test slices and Spring Modulith do:

* `@web_test` is `@WebMvcTest`: the modules that declare a `@rest_controller`, a `@rest_controller_advice` or the
  API's `BearerAuthentication`, and nothing else; a controller's use cases are `MockComponent`s, and so is a
  repository that an advice or the authentication asks. Its `@roles_allowed`, its advices and `signed_in_as` work as in
  the whole application. Like `@WebMvcTest`, which configures no datasource, it runs no migrations: its SQLite in
  memory has only the tables of the entities in the slice (snakeboot's own), made from the entities, so a migration
  in PostgreSQL's own SQL does not stop it.
* `@application_module_test("auction_house.invoicing")` is `@ApplicationModuleTest`: those packages and the modules
  right in the application's package (its root and its tokens), without the other bounded contexts; whatever they are
  used for is a `MockComponent`. It runs every migration of the application, as `migrate` does, so snakeboot's own
  tables and those another context's migrations change are there; `database=PostgreSQLContainer()` runs them on
  PostgreSQL.

```python
@web_test
class TestAuctionRestController:
    client: Autowired[RestClient]
    place_bid: MockComponent[PlaceBidUseCase]

    def test_a_bid_that_is_too_low_answers_409(self) -> None:
        when(self.place_bid.execute).then_raise(BidTooLowError("The highest bid is 150."))

        response = self.client.post(f"/api/auctions/{AUCTION}/bids", json={"amount": 120}, headers=signed_in_as(...))

        assert (response.status_code, response.json()["code"]) == (409, "bid_too_low")
```

A dependency that nobody gave stops the test and names it, as Spring's context does that does not load: `Parameter
'open_auction' of AuctionRestController has an unknown dependency on OpenAuctionUseCase`. A module that declares a
section stays in every slice, since the configuration reads every table: give sections a module of their own. And
what a slice leaves out stays out, even where a module it holds imports it: wireup registers a module's imports too,
so snakeboot leaves out every member defined in a module the scan excludes.

Three more things a test may ask for:

* `Autowired[LocalServer]` serves the application over HTTP on a free port, like
  `@SpringBootTest(webEnvironment = RANDOM_PORT)` with `@LocalServerPort`: `server.url`, and `server.client()` calls it
  over the network, with the lifecycle running. For what the client in the test's process cannot show: a browser,
  CORS, a stream of server-sent events as it arrives.
* With `[oauth2]`, `Autowired[AuthorizationServer]` (`snakeboot.oauth2.testing`) stands in for Keycloak: it signs real
  JWTs, `keycloak.signed_in("carol", realm_access={"roles": ["auctioneer"]})`, which the application's own
  `JwtBearerAuthentication` checks and its own `roles_of` maps, as in production; `exp=` or `iss=` shows what it
  refuses. `signed_in_as` keeps working beside it.
* `eventually(check, within=5)` tries a check until it holds, like Awaitility, for code on a thread of its own: the
  scheduler, listeners with the lifecycle running, a `LocalServer`.

Underneath, `TestApplication` starts the application as it runs, from its `application.toml`, like `@SpringBootTest`
with `@AutoConfigureTestDatabase`, with that infrastructure: `overrides` replace components with doubles, or with
`SPY` wrap them in a spy before anything that depends on them is built (`overrides={PaymentPort: SPY}`, what a
`SpyComponent` does), `environment=TestEnvironment(profile=..., properties=..., database=...)` says where it runs and
`only=WebSlice()` or `only=ModuleSlice(("...",))` how much of it. `client()` calls the REST API in the same process,
without a server, like `MockMvc`; used as a context manager, the lifecycle runs around it. A test may use it directly:

```python
def test_a_started_game_can_be_read() -> None:
    with TestApplication.start(TictactoeApplication, overrides={GamePlatformPort: FakePlatform()}) as app:
        client = app.client()
        created = client.post("/api/tictactoe/games", json={"players": ["ann", "bob"]})

        assert client.get(f"/api/tictactoe/games/{created.json()['game_id']}").status_code == 200
        assert app.get(GameRecords).count() == 1
```

`RecordingTransactionManager` runs `@transactional` use cases without a database, and `declared_classes` lets an
architecture test compare what the source declares with what the component scan found.

## Design rules

* Imitate the basics, not all of Spring: no AOP, no cron, no message broker other than RabbitMQ.
* Fail at start-up, not at the first request: a broken controller, repository, command, listener, root or
  configuration stops the application.
* An application imports snakeboot, never the framework underneath: only `snakeboot.fastapi_web`,
  `snakeboot.sqlalchemy_data`, `snakeboot.redis_cache` and `snakeboot.boot` know FastAPI, SQLAlchemy, Alembic or Redis,
  and only `snakeboot.pytest_testing` knows pytest, so another framework means another binding, not other applications.
  It names no container either: `snakeboot.stereotype` declares its components, on wireup.
* Each package knows as little as possible; `uv run lint-imports` enforces it.

## Develop

```bash
uv sync
uv run pre-commit install
uv run pytest            # tests, including the import contracts
uv run ruff check        # Clean Code rules
uv run mypy              # strict
```

The PostgreSQL tests (migrations, JSONB, pgvector, `SKIP LOCKED`, the scheduler locks) run when `SNAKEBOOT_TEST_POSTGRESQL_URL` names a database they may
fill and empty:

```bash
docker run -d --rm -p 55432:5432 -e POSTGRES_PASSWORD=snakeboot pgvector/pgvector:pg17
SNAKEBOOT_TEST_POSTGRESQL_URL=postgresql+psycopg://postgres:snakeboot@localhost:55432/postgres uv run pytest
```

The RabbitMQ tests (dead letters, queue arguments, heartbeats during a back-off and during a long handling) run when `SNAKEBOOT_TEST_RABBITMQ_URL`
names a broker on which they may declare and delete queues:

```bash
docker run -d --rm -p 55672:5672 rabbitmq:4-management
SNAKEBOOT_TEST_RABBITMQ_URL=amqp://guest:guest@localhost:55672/%2F uv run pytest
```
