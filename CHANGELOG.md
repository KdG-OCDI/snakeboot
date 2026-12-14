# Changelog

snakeboot follows [semantic versioning](https://semver.org/). While the version starts with `0.`,
a minor release may break the API: pin `snakeboot>=0.23,<0.24`.

## 0.23.0

Several consumers per queue. Backwards compatible: an application on 0.22 changes nothing.

- **`concurrency` on `@rabbit_listener`**: `@rabbit_listener(..., concurrency=4)` gives a queue four consumers, like
  Spring's `concurrency`. Each takes one message at a time (prefetch 1) on a thread and connection of its own, so a
  method that waits minutes for a language model no longer holds up the messages behind it. The method is then called
  from several threads at once. Without it a queue has one consumer, as before.
- **`[rabbitmq.listener.concurrency]`**: the consumers per queue for one installation, over what the code says
  (`"reports.requested" = 4`). A queue named there that no listener consumes stops the start-up, and so does a
  count below one. Its threads are named `snakeboot-rabbit-<queue>-<n>`.

## 0.22.0

A schema per bounded context in one database (#48). Backwards compatible: an
application on 0.21 changes nothing.

- **A schema per bounded context** (#48): `@entity("game", schema="game")` puts the table in that schema of the
  application's one `[database]`, like JPA's `@Table(schema = ...)`; without `schema` nothing changes. A `ForeignKey`
  names a table in another schema as SQL does: `"game.game.id"`. On PostgreSQL `make_migration` compares the default
  schema and the schemas the entities name, no other, and writes `CREATE SCHEMA IF NOT EXISTS` before the tables of a
  new one. The history of the migrations stays in the default schema; `baseline_version` counts the tables of the
  entities' schemas too. SQLite has no schemas: its engines translate every schema to `main`, and two entities that
  name one table in different schemas are refused there. A schema organises the tables but isolates nothing: one
  connection and one database user reach them all.

## 0.21.0

What an application on Django needs to move, a browser frontend served by the same application among them (#47).

- **Sign-in sessions** (#41): with the table `[server.session]`, a browser signs in once and stays signed in through
  an `HttpOnly` cookie, like Spring Session with Spring Security. An endpoint takes the browser's `Session` as a
  parameter, like `HttpSession`: `sign_in(principal)` signs in under a new session id (against session fixation),
  `sign_out()` ends it, and a few attributes travel with it, signed in or not. `timeout` slides on (at most once a
  minute), `absolute_timeout` does not; `cookie_name`, `secure` and `same_site` shape the cookie. With `[database]` the
  table `snakeboot_session` keeps the sessions (by the SHA-256 of their id) and belongs to the schema, so
  `make_migration` writes it; without, the memory of the process. An unsafe call of a session carries its CSRF token,
  like Spring Security's `CookieCsrfTokenRepository` (cookie `XSRF-TOKEN`, header `X-XSRF-TOKEN`), and no unsafe call
  without a bearer token comes from a page of another origin: 403 `invalid_csrf_token` and `cross_origin_request`,
  errors an advice may answer. A call with a bearer token needs neither. `signed_in_as` works on an API with sessions
  alone; the client of a test calls over `https://` when the cookies are secure. An endpoint that takes a `Session`
  without the table stops the start.
- **`Redirect`** (#41): an endpoint that returns `Redirect("/")` sends the browser on, 302 by default, like
  `"redirect:/"`.
- **Static resources** (#43): the files of `static/` in the application package answer where no route does, like
  `classpath:/static/`, with their `ETag`; with a `static/index.html`, every path outside `/api`, `/health` and
  `/metrics` that names no file answers it (a single-page frontend), and the files of `static/assets/` are kept for a
  year. An application without `static/` serves nothing new.
- **Security headers** (#43): every answer carries `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` and,
  where it names no caching of its own, `Cache-Control: no-store`, Spring Security's defaults. `[server.headers]` adds
  `content_security_policy` (not on Swagger UI's page), `frame_options = "SAMEORIGIN"`, `hsts` and `referrer_policy`.
  **Breaking:** an answer that a page of another origin showed in a frame, or that a browser cached, no longer is.
- **The health answers any host** (#44): `/health`, `/health/liveness` and `/health/readiness` answer the platform's
  probes whatever host name they use, as Spring Boot filters no hosts; every other path still answers only
  `[server] allowed_hosts`.
- **One component per call** (#44): `scope="request"` on `@component`, `@service` or `@repository`, like
  `@RequestScope`: built once per HTTP call, the first time the call uses it, and handed to components built once
  through a proxy. Outside a call it raises `RequestScopeNotActiveError`; `TestApplication.request_scope()` opens one in
  a test. Generic request interceptors, also asked in #44, are left out: what they were for, a per-call cache and a
  per-call choice, the request scope does without one.
- **Many and large uploads** (#42): an endpoint takes `list[UploadedFile]` for every file of one name and `list[str]`
  for every field of one name. An `UploadedFile` reads its temporary file: `open()` as a stream and `transfer_to(path)`
  without holding it in memory; `content` and `size` stay. The server keeps at most 64 KiB of one uploaded file in
  memory (Starlette's own 1 MiB would fill a gigabyte with a thousand files). `[server] max_request_size` limits a whole
  form (`UploadTooLargeError`, whose `parameter` is then None), before its body is read when it says its size;
  `max_upload_parts` (2000 without it) the files and fields of one form, beyond which it is an invalid request.
  **Breaking:** `UploadedFile` is no dataclass any more; build it as before, from bytes, or from a binary stream.
- **Migrations per database** (#45): next to the shared migrations of `migrations/`, `migrations/postgresql/` and
  `migrations/sqlite/` hold what only that database runs, like Flyway's `{vendor}`. `migrate` runs the shared ones and
  its database's; the tests run SQLite's in memory and PostgreSQL's in `PostgreSQLContainer()`, and stop when the two
  reach different versions (`refuse_dialects_apart`). `make_migration` writes into its database's directory, and on
  PostgreSQL SQLite's version too, from a database in memory. An application without these directories runs as before.
- `ConditionalModules` takes a tuple of sections that must all be there, and a nested table (`SessionProperties`) as a
  condition. `ControllerScan.find(sessions=...)`, `add_routes(..., limits=...)` and the `authentication` and `guard`
  of `FastApiEndpointFactory` are what the binding needs for the above.
- Not in this release: signing in with OpenID Connect as a client (#46). An application keeps its own code for it, on
  `Session` and `Redirect`.

## 0.20.0

- `@rabbit_listener(routing_key=...)` and `@rabbit_stream_listener(routing_key=...)` take a tuple of routing keys as
  well, like `@QueueBinding(key = {...})`: the queue or stream is bound once for each key, and the method takes what
  any of them matches. An empty tuple stops the start. **Breaking:** `RabbitListenerMapping` and
  `RabbitStreamListenerMapping` hold `routing_keys`, a tuple, instead of `routing_key`; `matches(routing_key)` tells
  whether a message sent with that key reaches the method.
- A listener's connection keeps answering the broker's heartbeats while the method works on a message, not only
  between two attempts: the method runs on a thread of its own, with the context of the listener's thread (its
  trace), while the listener's thread answers the broker. Before, a method that took longer than the heartbeat
  timeout, such as one that waits minutes for a language model, lost the connection, and RabbitMQ handed the message
  to another consumer while the first still worked on it: handled twice. This holds for queue and stream listeners.

## 0.19.0

- A listener method (`@event_listener`, `@transactional_event_listener`, `@application_module_listener`) works on any
  component, as Spring finds an `@EventListener` or an `@ApplicationModuleListener` on any bean: `@component` or
  `@service` on the class is all it takes, as for an `@scheduled` or `@rabbit_listener` method. Before, a listener
  method on a class without `@application_event_listener` stopped the start. One on a class that is no component still
  does, now with `add @component`.
- `@application_event_listener` is no longer needed. It still works, also next to the new way, and goes in a later
  minor release: replace it with `@component`.
- The documentation compares `TestApplication.client()` with `MockMvc`, which it resembles (the application in the
  test's process, without a server), not with `TestRestTemplate`, which `Autowired[LocalServer]` resembles. Its
  example `FixedClock` takes no `now`: it stands still at a fixed moment until a test moves it on.

## 0.18.0

- `@externalized("exchange::key")` on an event class sends its events to RabbitMQ as well, like Spring Modulith's
  `@Externalized`: through the event publication registry, after the commit, so they reach the broker at least once,
  with the publication's identifier as message id. The outbox table is part of the schema once the application has an
  `@externalized` event; without `[rabbitmq]` such an event stops the start. Published outside a transaction, the
  event is sent at once, kept in no outbox. `needed_by` of `@entity` takes several marks, of methods or of classes. An
  application without `@externalized` events and `@application_module_listener` methods still starts no resubmission.
- `@rabbit_stream_listener(stream=..., exchange=..., routing_key=...)` reads a RabbitMQ stream: from its start, so a
  service builds a projection from the whole history of another's events, then on from the last message it handled.
  It claims the offset in the transaction that handles the message, in `snakeboot_stream_offset` with `[database]`
  (one upsert, which locks the offset, so of several processes one handles each message), in memory without one. It
  handles what its routing key matches; a stream declared with a retention of its own is read as it is. A message
  that keeps failing is never skipped: the listener reads on from it after a while, and subscribes again when
  RabbitMQ stops it. The `InProcessRabbitTemplate` hands messages to the stream listeners of a test, as RabbitMQ
  would. `MessageAttempts` tries a message for queue and stream listeners alike.
- A stream that is deleted and declared anew counts from 0 again; its listener finds that out and reads it from the
  start, like Kafka's `auto.offset.reset=earliest`, with a warning. `snakeboot_stream_offset` keeps a fingerprint of
  the last message handled and a generation: a listener that reads on asks for that message again, and another
  message at its offset, or a stream that ends before it (found twice, as a replica may be behind), is another stream.
  One process starts over (`StreamOffsets.start_over`), and a claim of the old generation moves nothing.
  `StreamOffsets.claiming` takes a `StreamEvent`, `position` returns a `StreamPosition`;
  `ListenerTiming.stream_check_seconds` says how long a listener waits for its last message before it looks where
  the stream ends.

## 0.17.0

- **Breaking:** an `@application_module_listener` hears only an event published while a transaction runs, like Spring
  Modulith's `@ApplicationModuleListener`, which is a `@TransactionalEventListener` (#38). Published outside one, and
  so in an application without a database, the event is skipped and stored nowhere; before, it was handed over at
  once. `@application_module_listener(..., fallback_execution=True)` hands it over at once, kept in no registry.

## 0.16.0

- `serve` and `run_lifecycle` print snakeboot's banner, with its version, where the log lines go, like Spring Boot's
  banner. `[server] banner = false` leaves it out, like `spring.main.banner-mode=off`; so does
  `[logging] format = "ecs"`. A command that ends by itself (`migrate`, `help`, an application's own) prints none.
- Fixed: a test run ended with lines such as `INFO ...OneThreadAtATimePool: Pool recreating`. Since 0.15.0 the
  applications the tests kept closed after pytest stopped capturing; they now close with the last test, inside it.

What follows brings snakeboot's defaults in line with Spring where a student would otherwise learn the wrong thing.

- **Breaking:** a `@transactional` call inside a running transaction joins it, like Spring's default
  `Propagation.REQUIRED`, instead of opening a savepoint (#18). An exception that leaves a joined call marks the whole
  transaction rollback-only, also when a caller catches it; the outermost call then rolls back and raises
  `UnexpectedRollbackError`. `@transactional(propagation=Propagation.NESTED)` keeps the savepoint of before;
  `Propagation.REQUIRES_NEW` runs an independent transaction on a connection of its own (PostgreSQL; SQLite refuses
  it with `IllegalTransactionStateError`). `Database.transaction(definition)` and `TransactionManager.atomic(definition)`
  take a `TransactionDefinition`.
- `@transactional(no_rollback_for=..., read_only=True, isolation=Isolation.X)` (#36): an exception named in
  `no_rollback_for` commits, then reaches the caller; a read-only transaction refuses to write a changed entity
  (`ReadOnlyTransactionError`), and PostgreSQL refuses any write; an isolation applies to a transaction the call
  starts, and a joined call that asks one is refused. Every other exception rolls back, as before. No `timeout`.
- **Breaking:** a `@transactional_event_listener` hears only an event published while a transaction runs, as in
  Spring (#22): outside one it is skipped, also without a database, unless it says `fallback_execution=True`. Before,
  it ran at once, or raised `TransactionManagerNotInstalledError` without a database.
- `@transactional_event_listener(..., phase=TransactionPhase.X)`: `BEFORE_COMMIT`, `AFTER_COMMIT` (the default),
  `AFTER_ROLLBACK` and `AFTER_COMPLETION`, like Spring's `TransactionPhase` (#35). `TransactionManager` gains
  `in_transaction` and `register(phase, callback)`; a manager of an application's own implements them.
- **Breaking:** the audit fields are filled when an entity is written (the flush), not in `save` (#21): a change a
  transaction makes to an entity it loaded is audited without `save`, with the principal and the moment of the flush,
  and an entity that did not change keeps its audit fields and version. Use the entity `save` returns: the one passed
  in is not changed when the session copies it.
- **Breaking:** `save_all` is atomic, like Spring Data JPA's `saveAll` (#19): without a running transaction, all of
  the entities or none; inside one, its failure marks it rollback-only.
- `save_and_flush`, `save_all_and_flush` and `flush()` on every repository, like `JpaRepository` (#34). `save` still
  writes at once, unlike Spring Data JPA's; a flush is never a commit. `RepositoryOperations` gains `save_all` and
  `flush`.
- **Breaking:** without an advice for `InvalidRequestError`, a call that does not fit its endpoint is answered 400
  `{"code": "invalid_request", "detail": ...}`, as Spring MVC answers, instead of FastAPI's 422 in FastAPI's words
  (#31). The OpenAPI document says the status the API answers. An advice still chooses another.
- **Breaking:** `@roles_allowed` on a class that is no `@rest_controller`, or on a method that is no `@route`, stops
  the start: nothing would check it (#24).
- **Breaking:** a listener method on a class that is no `@application_event_listener`, or one that declares a return
  type, stops the start (#28): nobody would register it, and nobody publishes what it returns.
- **Breaking:** a `fixed_rate` keeps to the schedule of its first run, as Spring's `ThreadPoolTaskScheduler` does
  (#33): turns a long run delayed run back to back, instead of the schedule shifting. `ScheduledMapping.next_run`
  takes the time the run was due.
- Fixed: the comment that called after-commit callbacks Spring's `TransactionSynchronization.afterCommit`; their
  failures are logged and do not reach the caller, now documented as snakeboot's choice (#23).
- The README explains where snakeboot differs from Spring on purpose: `@transactional` on a call through `self` (#20),
  what `@application_test` replaces and what such a test does not show (#25), `as_type` (#26), calling a `@bean`
  yourself (#27), `@query` as native SQL (#29), the configuration (#30) and `CommandLineRunner` (#32).

## 0.15.0

- Tests that ask the same application share one start of it, like Spring's test context cache (#17). The pytest
  plugin keeps a started application per set-up (application, profile, properties, database, slice, mocks, spies,
  test components), at most 32, and resets it between two tests: the database is again what the migrations built,
  the cache, the published events and the broker in this process are empty, mocks and spies forget their answers
  and calls, and every test component is built anew, in place. `TestApplication.reset()` and `resume()` do the same
  for a test that starts its application itself.
- **Breaking, in tests:** what a component of the application itself keeps in memory now reaches the next test. A
  test that changes such a thing is marked `@dirties_application`, like `@DirtiesContext`: the application closes
  after it, and the next test starts it anew. A test component is rebuilt by calling its `__init__` again on the
  same object.
- An application starts quicker: wireup 2.13 walks the dependencies of every component again wherever another
  shares them (maldoinc/wireup#154), three quarters of the start of an application of some three hundred
  components. snakeboot makes it decide once per component, for wireup 2.13 only; another version is left as it is.
- `InMemoryCache.clear()` and `InProcessRabbitTemplate.clear()` forget what they hold.
- `ApplicationContext.install_transactions()` makes an application's `TransactionManager` the one of `@transactional`
  again, for a process that keeps several started applications.

## 0.14.0

- `snakeboot.stereotype`: an application declares its components in snakeboot's terms, like the annotations of
  `org.springframework.stereotype`, and no longer imports wireup. `@service` (a use case), `@repository` (the adapter
  of a repository port) and `@component` (anything else) make a class a component: built once, its dependencies by
  type. They do the same; the name says what the class is, and `stereotype_of(cls)` or
  `ComponentScan.classes_marked(STEREOTYPE_ATTRIBUTE)` tells an architecture test. `as_type=` names the port others
  ask for and `qualifier=` tells two components of one type apart, as wireup's `@injectable` does.
- `@bean` declares a function that builds a component, like a `@Bean` method; `Qualifier("name")` in
  `Annotated[...]` asks for the component with that qualifier, like `@Qualifier`.
- Nothing breaks: wireup's `@injectable` and `Inject(qualifier=...)` keep working, also next to the stereotypes, so an
  application moves when it suits. To move: `from wireup import injectable` becomes
  `from snakeboot.stereotype import service` (or `repository`, `component`), `@injectable` on a function becomes
  `@bean`, and `Inject(qualifier=X)` becomes `Qualifier(X)`.
- New refusals, when the module is imported: a stereotype on a function (`InvalidComponentError`, which names `@bean`),
  `@bean` on a class, and a class declared `as_type=` an abstract class it does not extend. A Protocol is not checked.
- The messages of a `@scheduled` or `@rabbit_listener` method on a class that is no component say `add @component`.
- The README says what an application shares with snakeboot: Pydantic, for a request body, a message and a `Section`.

## 0.13.2

- A table of snakeboot's own is part of the schema only once a method needs it, as a starter's table in Spring Boot:
  `snakeboot_event_publication` once the application has an `@application_module_listener`,
  `snakeboot_scheduler_lock` once it has a `@scheduler_lock`. In 0.13.0 and 0.13.1 the database of every
  `@application_test` demanded both of every application with `[database]`, so one without those methods, whose
  migrations rightly lack them, stopped every test with `The migrations do not build the tables of the entities`;
  and `make_migration` wrote them into its first migration whether it needed them or not. Spring Boot has no
  `event_publication` or `shedlock` table before Spring Modulith's or ShedLock's starter either. Migrations that do
  create them still may: a table no entity needs is left alone.
- `@entity(..., needed_by=...)` names the mark of the methods that need a library's table, which snakeboot's own
  tables use (`APPLICATION_MODULE_LISTENER_ATTRIBUTE`, which `@application_module_listener` now leaves besides the
  listener's mark, and `SCHEDULER_LOCK_ATTRIBUTE`); `EntityDescription` has the field `needed_by` (None by default).

## 0.13.1

- `Version()` documents its form for a `NOT NULL` column, as in a schema another tool made:
  `Annotated[int, Version()] = 0`; a new entity still gets 1. `Annotated[int | None, Version()] = None` makes a column
  that may be empty, which the schema checks report against a `NOT NULL` one.
- A `%` in a migration (in `LIKE 'C%'`, a default or a comment) no longer stops `migrate` on PostgreSQL: the script
  goes to the driver without parameters, so psycopg no longer reads `%` as the start of a placeholder.
- `DatabaseProperties(...)` built in code takes a key given as `None` as no key: `file=None` next to a server's keys,
  or the server's keys as `None` next to `file`, is no longer refused as "a server or a file, not both".
- A web slice (`@web_test`) runs no migrations, like `@WebMvcTest`, which configures no datasource: its SQLite in
  memory has only the tables of the entities in the slice (snakeboot's own), made from the entities. In 0.13.0 every
  slice ran every migration of the application, so a `V1` from `pg_dump` in PostgreSQL's own SQL
  (`GENERATED BY DEFAULT AS IDENTITY`, `::text` casts), which SQLite refuses, stopped every `@web_test`, and it takes
  no `database=`. A module slice (`@application_module_test`) still runs every migration of the application, as
  0.13.0 does, on SQLite or with `database=PostgreSQLContainer()`. What a controller, an advice or the authentication
  needs from outside the slice, a repository too, is a `MockComponent`, as in Spring.
- An environment variable named like a section is no longer read as its whole table: only `SECTION__KEY` and
  `SECTION__TABLE__KEY` set a value, as the README says, like Spring Boot's binder, which ignores a plain value at a
  name that has nested properties. Before, `AI_AGENT=claude-code_...`, which coding agents set, stopped an
  application with an `[ai_agent]` section at start-up with pydantic-settings' `error parsing value for field
  "ai_agent"`, and a host's `SERVER`, `DATABASE` or `CACHE` would have done the same, or made an absent optional
  table present.
- `python -m myapp help`, `help <command>` and no command list the commands again when a value is missing or
  invalid, as 0.7 promised: which commands there are depends on the tables the files and the environment have
  (`migrate` comes with `[database]`), not on their values (`sections_with_a_table`). Any other command whose
  configuration is invalid stops with exit status 1 and one line per problem that names the key and the variable
  that sets it, `myapp migrate: database.password is missing: set it in application.toml or DATABASE__PASSWORD`,
  instead of pydantic's traceback; so does a missing `application.toml`. Outside the command line (`TestApplication`,
  `load_configuration`, the server's processes) the configuration still raises pydantic's `ValidationError`, now
  with those sentences as notes (`configuration_problems`).

## 0.13.0

What an application needs to move to snakeboot with its production data, and tests that run the real migrations:

- Connecting to the PostgreSQL server of `[database]` gives up after 10 seconds, like the `connectTimeout` of
  PostgreSQL's JDBC driver. Before, psycopg waited 130 seconds per address, and on Windows even a refused connection
  failed only then: `migrate` or the start seemed to hang for over four minutes when the server was not running.
- A `@test_component` nested in a test class holds for that class only, like a static nested `@TestConfiguration`: a
  hand-written fake for a few tests, which wins over the project's test component of the same component. A pytest
  class nested in it sees it too, as a JUnit `@Nested` class does, and the innermost wins; beside a `MockComponent` of
  the same component in the same class, it stops the test. The source scan no longer counts a class nested in a class
  or a function as one of the project's test components or applications. **Breaking:** a `@test_component` grouped in
  a plain class (`class Doubles:`) held for every test before; it now holds for that class only, so move it to the
  module's top level.
- A `@rabbit_listener` message that keeps failing is no longer lost (#1), as in Spring Boot: the optional table
  `[rabbitmq.listener.retry]` (`max_attempts`, `initial_interval`, `multiplier`, `max_interval`, like
  `spring.rabbitmq.listener.simple.retry.*`) tries it again with exponential back-off, and
  `@rabbit_listener(..., dead_letter=True)` declares the durable queue `<queue>.dead-letter`, where RabbitMQ then
  moves what the listener refuses for good, as Spring's `RejectAndDontRequeueRecoverer` does with the queue's
  `x-dead-letter-exchange`. `RejectAndDontRequeueError` and an unreadable body are still refused at once, without a
  retry. Without the table a message is tried three times, a second apart, as before; during a pause the connection
  keeps answering the broker's heartbeats.
- The start-up declares the exchange, queues and binding of every listener before any consumes, and a declaration
  RabbitMQ refuses stops it with `AmqpDeclarationError`, instead of a listener that tries again every five seconds
  as if the broker were down. A queue that exists without the dead-letter queue its listener now asks for is one:
  the message says how to migrate it (delete the queue while it is empty, or use a policy), and so does the README.
- `InProcessRabbitTemplate.dead_lettered` holds what a listener with `dead_letter=True` refused, and every
  `RefusedMessage` has its `dead_letter_queue` (None without one).
- **Breaking:** on SQLite in memory, `@application_test` runs the application's own migrations instead of creating
  the tables from the entities, like Flyway on H2 in Spring Boot's tests: the scripts `migrate` runs, once per
  process, in a template database that every test copies. First the migrated schema is compared with the entities,
  like `ddl-auto=validate`: a table, column, NOT NULL or index the migrations lack stops every test, with the SQL
  `make_migration` would still write (the types are compared on PostgreSQL only, as SQLite takes any type name). A
  migration that SQLite rejects stops them too, with its name, and so does a generated key that SQLite would not
  number (declared otherwise than `INTEGER PRIMARY KEY`, such as `BIGSERIAL`). To move: let `make_migration` write
  what the migrations lack, snakeboot's own tables included; an application whose migrations need PostgreSQL's own
  SQL runs its tests with `@application_test(database=PostgreSQLContainer())`. An application without migrations
  keeps the tables of its entities.
- A slice (`@web_test`, `@application_module_test`) runs every migration of the application, on SQLite and on
  PostgreSQL alike, as `migrate` does, instead of those of the contexts it starts: snakeboot's own tables, or a table
  another context's migration changes, are there.
- The SQLite of a test keeps a UUID as text with its dashes: in a column a migration declared `UUID`, which SQLite
  reads as a number where it can, `UUID(int=7)` would have become 7.
- `in_memory_database(entity_types, migrations=...)` returns a database on that schema, `in_memory_database()` an
  empty one as before; `postgresql_database(image, entity_types, migrations=...)` runs the migrations given.
- A test that replaces the `Database` with its own gets it as it gave it: snakeboot creates no tables in it.
- A database whose schema was made before its migrations is baselined (#12), like Flyway's `baseline-on-migrate`
  with `baseline-version`: with the optional `[database] baseline_version = 1`, `migrate` finds tables but no history
  of migrations (or an empty one), records V1 and every migration before it as run without running them, and prints
  `Baselined V1__...sql`; then it runs the later ones. A fresh database runs every migration, the in-memory and
  PostgreSQL databases of the tests included, and a database with a history is never baselined. A baselined row keeps
  the checksum `baseline`, which is never compared with the script, as Flyway skips its baseline row. A
  `baseline_version` that names no migration stops `migrate`; without the key nothing changes, except that a first
  migration that fails on tables made before the migrations says to set `baseline_version`.
  `SchemaMigrations.migrate()` returns a `MigrateResult` (`baselined`, `applied`) instead of the list it ran.
- On PostgreSQL, `migrate` resets the session's settings after every script (`RESET ALL`). A script as `pg_dump`
  writes it begins with `set_config('search_path', '', false)`, after which neither the history row nor the next
  script found its tables.
- An endpoint receives an uploaded file (#10), like Spring's `MultipartFile`: a parameter of type `UploadedFile`
  (`filename`, `content_type`, `size`, `content`) is filled from the part of the same name of a `multipart/form-data`
  form, whose other fields fill the endpoint's other parameters outside the path. The OpenAPI document shows the
  form, with a file picker in Swagger UI. `snakeboot[web]` brings python-multipart for it.
- The optional key `[server] max_upload_size`, like `spring.servlet.multipart.max-file-size`: a number of bytes or a
  size such as "20MB" or "20MiB"; without it, 1 MiB, Spring Boot's default. A larger file never reaches the endpoint:
  it raises `UploadTooLargeError`, which an advice answers, and without one the API answers 413
  `{"code": "upload_too_large", "detail": ...}`. An `application.toml` without the key needs no change; code that
  builds a `ServerProperties` itself passes `max_upload_size=None`, as it passes `retry=None` to
  `RabbitListenerProperties`.
- An endpoint answers with a file (#11), like Spring's `ResponseEntity<Resource>`: it returns
  `FileDownload(content, media_type, filename=..., inline=...)`, and the answer holds the bytes, the media type as
  `Content-Type` and `Content-Disposition: attachment` (or `inline`) with the file name, in UTF-8 in `filename*` when
  it is not plain ASCII and as near as ASCII gets in `filename` (RFC 6266), and `X-Content-Type-Options: nosniff`.
  `@route.get(..., produces="application/pdf")`, like `@GetMapping(produces = ...)`, names the media type in the
  OpenAPI document, which shows a binary answer (of any media type without it). With `[cors]` the script of an allowed
  page may read `Content-Disposition`.
- The start stops on an `UploadedFile` that is not one plain parameter (a list, an optional file, a default), on an
  upload on a GET or DELETE, and on `produces` on an endpoint that answers with something else than a `FileDownload`.
- An entity describes the unique constraints and indexes of an existing schema with their own names (#7), so
  `make_migration` and the schema checks of the tests no longer propose to drop them:
  `@entity(..., unique_constraints=(UniqueConstraint(name, *columns),))`, like JPA's `@UniqueConstraint`, and `Index(name, *columns, unique=True, where="...")`, a unique
  index, partial with `where` (whose condition the schema checks leave alone). On PostgreSQL a unique constraint
  (Django's `UniqueConstraint`) and a unique index (one with a `condition`) are different objects: each compares
  equal to the one the entity declares, and not to the other.
- `ForeignKey("funding_call.id", on_delete="cascade", name="...", deferred=True)` on a column, like `@JoinColumn`
  with `@ForeignKey` and Hibernate's `@OnDelete` (#8). `make_migration` writes it, and the schema check on PostgreSQL
  compares its columns, its target, its `ON DELETE` and whether it is `DEFERRABLE INITIALLY DEFERRED` (as Django
  declares every foreign key there), but not its name. The database in memory of a test enforces it as production
  does, since SQLite's foreign keys are on: deleting a row cascades, or is refused while rows refer to it. There are
  no relationships: a repository loads the rows that refer to another. The column it refers to is an entity's of the
  same application, or of the same slice in a test; another stops the start (`InvalidEntityError`), as does
  `on_delete="set null"` on a field that is never empty.
- `Annotated[int, BigInt()]` and `Annotated[int, SmallInt()]` make a BIGINT and a SMALLINT, like Java's `long` and
  `short` (#9): an amount past 2,147,483,647 fits, and Django's `BigIntegerField` and `SmallIntegerField` compare
  equal instead of being altered to INTEGER. SQLite keeps every whole number alike.
- A listener may inject a use case that publishes events (#13), as a listener between two bounded contexts does:
  listener -> use case -> `ApplicationEventPublisher` -> every listener was a cycle that stopped the start, and the
  way out was a lookup in the `ApplicationContext` when the event arrived. As in Spring, the publisher now depends on
  no listener: it keeps them in an `ApplicationEventListenerRegistry`, and `ApplicationContext.refresh` builds every
  `@application_event_listener` once the container is built and registers it (`EventListenerMethodProcessor`, like
  Spring's), so a listener that cannot be built still stops the start, not the first event. A start that fails closes
  the context it began. `ApplicationEventPublisher.register(listeners)` adds listeners, and
  `refresh(..., prepare=...)` replaces components before the listeners are built, as `TestApplication` does with the
  `@test_component`s and the spies, which therefore reach the listeners. **Breaking:** a wireup container built
  without `ApplicationContext` registers its listeners itself, with
  `get(EventListenerMethodProcessor).register_listeners()`.
- `SPY` (`snakeboot.boot.testing`) as the double of a type in `TestApplication.start(overrides=...)` wraps the
  application's own component in a spy before anything that depends on it is built, like `@MockitoSpyBean`, so the
  spy records what a listener calls too: `overrides={PaymentPort: SPY}`. A `SpyComponent` of an `@application_test`
  passes it. `TestApplication.spy(T)` after the start still spies on what is built later, but not for the listeners,
  which were built when the application started.

Moving an application from 0.12:

| 0.12 | 0.13 |
|---|---|
| a test on SQLite in memory got the tables of the entities | it runs the application's migrations and checks the entities against them: let `make_migration` write what the migrations lack, or test with `PostgreSQLContainer()` when they need PostgreSQL's own SQL |
| a slice ran the migrations of its own contexts | it runs every migration of the application |
| a `@test_component` inside a plain class held for every test | it holds for that class only: move it to the module's top level |
| a listener was built when the publisher was first needed | every listener is built when the application starts, for a command such as `migrate` too |
| a wireup container built without `ApplicationContext` gave the publisher its listeners | it calls `get(EventListenerMethodProcessor).register_listeners()` |
| `SchemaMigrations.migrate()` returned the migrations it ran | it returns `MigrateResult(baselined, applied)` |
| code that builds `ServerProperties`, `RabbitListenerProperties`, `RabbitListenerMapping` or `EntityDescription` itself | it also passes `max_upload_size`, `retry`, `dead_letter_queue` or `unique_constraints` |
| a refused declaration made a listener retry as if RabbitMQ were down | it stops the start with `AmqpDeclarationError` |

## 0.12.0

Tests in Spring Boot's style, without conftest.py, fixtures or settings:

- `@application_test`, like `@SpringBootTest`: every test it marks gets the application, started anew, and what it asks
  for by type, in its fields (a class) or its parameters (a function): `Autowired[T]`, like `@Autowired`;
  `MockComponent[T]`, a mock that replaces the component for one test, like `@MockitoBean`; `SpyComponent[T]`, the
  component wrapped in a spy, like `@MockitoSpyBean`; `Autowired[RestClient]`, a client of the REST API.
  `@application_test(application=..., profile=..., properties=...)` names the application, activates a profile and sets
  properties that win over every other source.
- `@test_component(replaces=ClockPort)`, like `@TestComponent` with `@Primary`: a class of the tests that replaces a
  component in every `@application_test`, built anew for each, and reachable by its own type (`Autowired[FixedClock]`).
- The application and the test components are found in the project's source on Python's path, as Spring Boot finds
  the `@SpringBootConfiguration`; the source is read, not imported, and `site-packages` is left alone.
- `when(mock.method).then_return(...)`, `then_raise`, `then_answer` and `verify(mock.method).called_once_with(...)`,
  `called_with`, `called_times`, `never_called`: Mockito, in the types of the port, so a type checker refuses an answer
  or an argument of the wrong type.
- `signed_in_as("ann", roles={"writer"})`, like spring-security-test's `jwt()`: the headers of a call by ann, which the
  application of a test accepts next to its own tokens; its own `@roles_allowed` decide.
- `snakeboot.pytest_testing`, the binding of `testing` to pytest: pytest loads its plugin through the entry point
  `pytest11`. `snakeboot[testing]` brings pytest.
- `@application_test(database=PostgreSQLContainer())`, like Testcontainers' `PostgreSQLContainer` with
  `@ServiceConnection`: the test runs on PostgreSQL in Docker. The application's own migrations build the schema
  once per process, in a template database that every test copies; first the migrated schema is compared with the
  entities, like `ddl-auto=validate`, and what `make_migration` would still write stops the tests, with that SQL.
  `snakeboot[testcontainers]` brings Testcontainers.
- `Autowired[PublishedEvents]`, like Spring's `ApplicationEvents` and Spring Modulith's `PublishedEvents`: every event
  the application published during the test, `of_type(AuctionClosed)`.
- With `[rabbitmq]`, a test's `RabbitTemplate` is an `InProcessRabbitTemplate`, like Spring AMQP's `TestRabbitTemplate`:
  it keeps every message in `sent` and hands it, as the same JSON, to the application's own `@rabbit_listener` methods
  whose queue a topic exchange routes it to, after the sender's commit; what a listener refuses lands in `refused`.
- `TestApplication.start(..., environment=TestEnvironment(profile=..., properties=..., database=...),
  test_components=...)`, `TestApplication.spy(T)`, `TestApplication.published_events`; `TestApplication.get` finds a
  double by its own type too; with `[cache]` a test gets an `InMemoryCache`; the API accepts the tokens of
  `signed_in_as`; `close()` drops the PostgreSQL copy of the test.
- `begin_configuration(..., profile=..., properties=...)` and `ApplicationContext.of(..., profile=..., properties=...)`;
  `ApplicationContext.refresh(..., additions=...)` adds wireup's injectables besides the modules;
  `ApplicationContext.replace_component` replaces a component of the built container, and names what it lacks.
- `snakeboot.rabbitmq.rabbit_listener_endpoints` finds the `@rabbit_listener` methods of an application, for the
  listener containers and the in-process template alike.
- Test slices: `@web_test`, like `@WebMvcTest`, starts the REST layer alone (the modules of the controllers, advices,
  authentication and sections), and `@application_module_test("auction_house.invoicing")`, like Spring Modulith's
  `@ApplicationModuleTest`, starts bounded contexts without the others. What a slice leaves out, a test gives as a
  `MockComponent`, which joins the container; a dependency nobody gave stops the test and names it.
  `TestApplication.start(..., only=WebSlice() | ModuleSlice(...))`.
- `snakeboot.component_scan.narrowed_application(application, modules)`: the application without those modules, its
  package, configuration and OpenAPI definition kept.
- What a module defines that the component scan excludes stays out of the container, even where a scanned module
  imports it: wireup registers a module's imports too, so an `exclude` let a component in through an import.
- `Autowired[LocalServer]` and `TestApplication.local_server()`, like `webEnvironment = RANDOM_PORT`: the application
  served over HTTP on a free port, with the lifecycle running; `server.url`, `server.port`, `server.client()`.
  `web_api(..., also_allowed_hosts=...)` lets it accept `127.0.0.1` besides `[server] allowed_hosts`.
- With `[oauth2]`, `Autowired[AuthorizationServer]` (`snakeboot.oauth2.testing`) signs real JWTs with a key of the test,
  `signed_in("carol", realm_access=...)`, which the application's own `JwtBearerAuthentication` checks and maps with its
  own `roles_of`. `JwtBearerAuthentication(properties, signing_keys=...)` takes the keys a test gives
  (`JwtSigningKeys`); without them, the issuer's key set, as before.
- `eventually(check, within=..., every=...)`, like Awaitility: tries a check until it holds, for code on a thread of its
  own.

Moving an application from 0.11:

| 0.11 | 0.12 |
|---|---|
| fixtures around `TestApplication.start(...)` and `application.get(...)` | `@application_test` with `Autowired`, `MockComponent` and `@test_component`; the fixtures keep working |
| with `[cache]`, a test without an override of `Cache` used Redis | it gets an `InMemoryCache` |
| with `[rabbitmq]`, a test's `RabbitTemplate` sent to the broker | it hands the message to the application's own `@rabbit_listener` methods, without a broker |
| a test's own `BearerAuthentication` double, such as static tokens | `signed_in_as(name, roles=...)`, or with `[oauth2]` the test's `AuthorizationServer` |
| `snakeboot[testing]` brought httpx2 | it brings pytest too, and pytest loads snakeboot's plugin by itself |
| a component of an `exclude`d module, imported by a scanned one, joined the container | it stays out |

## 0.11.1

- `migrate` on SQLite runs a script statement by statement in the migration's own transaction, so a failing script
  leaves no trace, as on PostgreSQL. 0.11.0 ran it with Python's `executescript`, which commits the open transaction
  first: the statements before the failing one stayed in the database while the history did not record the script,
  and the next `migrate` stopped on what was left. `snakeboot.sqlalchemy_data.sqlite.statements_of` splits a script
  where SQLite ends a statement, not at a `;` in a string, a comment or a trigger.
- The README renders again from the entity example on: a code block's closing fence had a sentence on its line.

## 0.11.0

- `[database]` is a PostgreSQL server or one SQLite file: `[database] file = "myapp.sqlite3"` keeps a service's
  database in that file, for a demo or a small tool on one machine. Every thread of the service shares it; a
  transaction takes SQLite's write lock when it begins (`BEGIN IMMEDIATE`), in WAL mode, and waits up to 30 seconds
  for another's, so threads that write at once wait for each other instead of failing. `migrate` and `make_migration`
  work on it in SQLite's dialect. A table with a server's keys and `file` stops the start.
- `snakeboot.sqlalchemy_data.sqlite`: `sqlite_file_engine` and `open_transactions_with_sqlalchemy`, which the database
  in memory of a test now shares.
- The migrations' history is read without SQLAlchemy's deprecated `Result.tuples()`: no more warnings.

Moving an application from 0.10:

| 0.10 | 0.11 |
|---|---|
| `DatabaseProperties.host`, `.port`, `.name`, `.user`, `.password` are `str`, `int`, `SecretStr` | they may be None (with `file`); a PostgreSQL table still needs every one of them |

## 0.10.2

- `snakeboot.sqlalchemy_data.testing`: the database in memory of a test lends its one connection to one thread at a
  time from inside SQLAlchemy's pool (`OneThreadAtATimePool`). 0.10.0 waited for it in the pool's checkout event,
  after the pool had already handed the waiting thread the record of the connection another thread held; that thread
  then never gave the connection back, and a test whose scheduler or listeners used the database next to it failed
  after ten seconds with "Another thread held the database in memory".

## 0.10.1

- `snakeboot.sqlalchemy_data`: a transaction's session holds every entity it read until the transaction ends, like
  JPA's persistence context. SQLAlchemy held an entity only while somebody else did, so an adapter that mapped a
  record to its domain object and let the record go read the row afresh at its next query, with a version another
  transaction had written meanwhile: a `Version()` never caught that lost update. A repository now hands out one object
  per row in a transaction, as the row was first read.

## 0.10.0

What most enterprise applications need from Spring Boot next: authorization, reliable events, optimistic locking,
the actuator, traces and structured logs, a lock for scheduled work, and CORS.

- `snakeboot.security` (standard library only): `Principal` moved here and has `roles` (`has_role`,
  `has_any_role`); `SecurityContext`, like `SecurityContextHolder`, holds the principal of the call in hand.
  `snakeboot.rest.Principal` is the same class.
- `snakeboot.rest`: `@roles_allowed("admin", ...)` on an endpoint or a controller, like `@RolesAllowed`: a caller with
  none of the roles is answered 403 `{"detail": "Forbidden"}`. An endpoint's own roles replace its controller's; roles
  on a public endpoint, or without a `BearerAuthentication`, stop the start. `BearerAuthentication.authenticate` may
  return a `Principal` with roles instead of an id. The web binding signs the caller in to the `SecurityContext` while
  the endpoint runs.
- `snakeboot.oauth2`: `JwtBearerAuthentication` returns a `Principal` whose roles are Keycloak's realm roles, its client
  roles for the audience and a plain `roles` claim; `roles_of(claims)` may be overridden.
- `snakeboot.data`: `Version()`, like JPA's `@Version`: an update holds only while the row has the version the entity was
  read with, else `OptimisticLockingFailureError`. `CreatedBy()` and `LastModifiedBy()` fill a `str | None` with the
  signed-in principal's name. A broken constraint is a `DataIntegrityViolationError`. `LockMode.PESSIMISTIC_WRITE_SKIP_LOCKED`
  is `SELECT ... FOR UPDATE SKIP LOCKED`.
- `snakeboot.events`: `@application_module_listener`, like Spring Modulith's `@ApplicationModuleListener`: after the
  commit, on the application's `TaskExecutor` (eight threads), in a transaction of its own, in the trace of the
  publisher. `ListenerMapping.delivery` (`Delivery`) replaces `ListenerMapping.after_commit`.
- `snakeboot.event_publication`: with `[database]`, the event publication registry, a transactional outbox like Spring
  Modulith's JDBC registry. The publisher's transaction writes one row of `snakeboot_event_publication` per module
  listener (the event as JSON); the listener's transaction deletes it. A failed or lost publication is delivered again,
  ten times at most, by a lifecycle component that also shows `snakeboot_event_publications_incomplete`. The optional
  table `[events]` (`EventsProperties`: `resubmit_every`, `in_flight`, `retry_after`, `max_attempts`) sets that timing,
  like `spring.modulith.events.*`.
- `snakeboot.scheduling`: `@scheduler_lock(name, at_most_for=..., at_least_for=...)`, like ShedLock's
  `@SchedulerLock`: one replica runs a turn, the others skip it. Every scheduled run is a trace of its own.
- `snakeboot.scheduler_lock`: with `[database]`, the locks as rows of `snakeboot_scheduler_lock`.
- `snakeboot.actuator` (wireup only): `HealthIndicator`, `ApplicationHealth` and `MeterRegistry` (counters, timers as
  histograms, gauges, in Prometheus's text format, without a client library). The database, Redis and RabbitMQ bring
  their indicators.
- `snakeboot.fastapi_web`: `/health` checks every indicator and answers 503 when one is DOWN; `/health/liveness` and
  `/health/readiness` for Kubernetes's probes; `/metrics` for Prometheus, with `http_server_requests_seconds` per
  method, route and status. Every call runs in a span of the caller's `traceparent`, or of a new trace. `[cors]`
  (`CorsProperties`) names the origins whose pages may call the API.
- `snakeboot.tracing` (standard library only): `TraceContext`, W3C Trace Context. The `RabbitTemplate` sends the
  `traceparent`, a `@rabbit_listener` continues it, and every log line carries the trace id.
- `[logging] format = "ecs"` (`LoggingProperties`) writes every log line as JSON in the Elastic Common Schema.
- `TestApplication` runs the `@application_module_listener` methods on the caller's thread. Its database in memory
  lets one thread at a time hold its one connection, so a call to the API, the scheduler, a listener and the
  registry's resubmission never begin a transaction inside another's (SQLite's "cannot start a transaction within a
  transaction").
- The README says where an application's files live: `application.toml` and its profiles in the application package
  (the package of the `@application_root` class, snakeboot's classpath root), migrations next to their entities,
  `static/` and `templates/` kept free for pages.
- `make_migration` writes the tables of snakeboot's own entities (`snakeboot_event_publication`,
  `snakeboot_scheduler_lock`) into the application's migrations.

Moving an application from 0.9:

| 0.9 | 0.10 |
|---|---|
| `/health` answers `{"status": "ok", "service": ...}`, always 200 | `{"status": "UP", "service": ..., "components": {...}}`, 503 when a part is DOWN |
| a liveness probe on `/health` | a liveness probe on `/health/liveness`, a readiness probe on `/health/readiness` |
| `JwtBearerAuthentication.authenticate(token) == "ann"` | `== Principal("ann", roles=...)` |
| `ListenerMapping(event_types, after_commit=True)` | `ListenerMapping(event_types, Delivery.AFTER_COMMIT)` |
| `python -m myapp make_migration` with `[database]` | writes `snakeboot_event_publication` and `snakeboot_scheduler_lock` once; run `migrate` |

## 0.9.0

- `python -m myapp serve` starts the web server, like the server Spring Boot embeds: uvicorn, where `[server] host`
  and `port` say, with `[server] workers` processes, each building the application and its lifecycle; `--reload`
  restarts it when a source file changes. An application needs no asgi.py any more, and a Dockerfile names no server.
  `asgi_application` stays, for a deployment that runs an ASGI server of its own.
- `[server]` has `host`, `port` and `workers`, which every application writes (`host = "0.0.0.0"`, `port = 8000`,
  `workers = 1` say).
- The application context is a component of its own container, under `ApplicationContext`.

Moving an application from 0.8:

| 0.8 | 0.9 |
|---|---|
| `myapp/asgi.py` with `application = asgi_application(MyApplication)` | nothing |
| `uvicorn myapp.asgi:application --host 0.0.0.0 --port 8000 --workers 2` | `python -m myapp serve`, with `[server] host`, `port` and `workers` |
| `uvicorn myapp.asgi:application --reload` | `python -m myapp serve --reload` |

## 0.8.0

snakeboot runs on FastAPI, SQLAlchemy and Alembic instead of Django, and an application sees none of them: its
entities, repositories, migrations and tests are in snakeboot's terms now too. 0.7 stays on the branch `release-0.7`.

- `snakeboot.application`: the application context, like Spring's `ApplicationContext`. It reads the configuration,
  builds wireup's container from the component scan, installs the transaction manager when there is a database, and
  runs the commands; it knows no framework. `snakeboot.boot` names the bindings: FastAPI for the REST API, SQLAlchemy
  with `[database]`, Redis with `[cache]`, RabbitMQ with `[rabbitmq]`. An application without a table imports none of
  them, and `python -m myapp help` answers without loading a web framework.
- `snakeboot.fastapi_web`: the REST API on FastAPI, under /api with Swagger UI at /api/docs and /health beside it.
  Controllers, advices, `Principal`, `BearerAuthentication`, `InvalidRequestError` and `ServerSentEvents` work as
  they did; a stream is documented as `text/event-stream`. `[server] allowed_hosts` is enforced by Starlette's
  `TrustedHostMiddleware` (`*`, `games.example.com`, `*.example.com`).
- `snakeboot.data`: entities and repositories, like Spring Data. `@entity` on a dataclass, with `Id`, `Column`,
  `Index`, `CreatedDate`, `LastModifiedDate`, `Json` (any JSON value; `Any` is JSON too) and `Vector`; `CrudRepository[E, ID]` interfaces whose methods are
  derived from their names (`find_by_status_and_join_deadline_less_than_equal`, `find_top_100_by_..._order_by_id_asc`,
  `count_by`, `exists_by`, `delete_by`, a `PageRequest`), `@query` for SQL, `@lock` for `SELECT ... FOR UPDATE`.
  snakeboot implements an interface when its module is imported; a method it cannot implement stops the start.
- `snakeboot.sqlalchemy_data` (extra `data`): the entities mapped to SQLAlchemy without the classes knowing it,
  `@transactional` on SQLAlchemy's session (a nested call is a savepoint), and migrations as plain SQL scripts next to
  the entities, like Flyway: `python -m myapp migrate` runs them once each, `python -m myapp make_migration "..."`
  writes the next one from what Alembic finds missing. PostgreSQL through psycopg; pgvector with the extra `vector`.
- `snakeboot.cache` and `snakeboot.redis_cache` (extra `cache`): a `Cache` of JSON values, in Redis with `[cache]`, in
  memory for a test.
- `snakeboot.boot.testing.TestApplication`: starts the application as it runs, with doubles for components and a
  database in memory whose tables come from the entities, and calls its REST API in the same process, like
  `@SpringBootTest` with `@AutoConfigureTestDatabase` and `TestRestTemplate`. Every test gets a fresh application.
- `run_lifecycle` is a `CommandLineRunner` of snakeboot's, and `help` lists snakeboot's commands apart from the
  application's.
- `ApplicationComponents` finds marked classes too, and `get` takes abstract classes and Protocols as mypy expects.
- wireup 2.13.1 or later: 2.13.0 cannot build a container in which a component depends on the event publisher of
  an application without listeners.
- Gone: `snakeboot.django`, `snakeboot.django_application`, `snakeboot.django_ninja`, `wsgi_application`,
  `DjangoConfigurer`, `ComponentScan.classes_extending`, the extras `django` and `ninja`, and `[server] secret_key`.

Moving an application from 0.7:

| 0.7 | 0.8 |
|---|---|
| `snakeboot[configuration,django,ninja]` | `snakeboot[configuration,web,data]` (+ `vector`, `cache`, `testing`) |
| `wsgi_application(MyApplication)` under gunicorn | `asgi_application(MyApplication)` under uvicorn |
| `[server] secret_key`, `SERVER__SECRET_KEY` | nothing |
| a Django model in an app with an `AppConfig` | an `@entity` dataclass, with the same table and index names |
| `Model.objects.filter(...)`, `select_for_update()`, `save()` | a `CrudRepository` interface: derived methods, `@lock`, `save` |
| `CosineDistance`, `annotate`, `values` | `@query("... embedding <=> CAST(:embedding AS vector) ...")` |
| `auto_now`, `auto_now_add` | `LastModifiedDate()`, `CreatedDate()` |
| `transaction.atomic()` in an adapter | `@transactional` |
| Django migrations, `python -m myapp migrate` | `migrations/V1__....sql` next to the entities, `python -m myapp migrate` |
| `makemigrations` | `python -m myapp make_migration "description"` |
| `django.core.cache.caches["default"]` | an injected `Cache` |
| pytest-django, `settings_under_test.py`, `django_db` | `TestApplication.start(MyApplication, overrides={...})` |
| `django.test.Client`, `get_app_container().override(...)` | `app.client()`, `overrides=` |
| a 422's `loc` `["body", "body", "title"]` | `["body", "title"]` |
| `python -m myapp runserver` | `uvicorn myapp.asgi:application --reload` |

## 0.7.0

An application speaks snakeboot, not Django: its entry points, controllers, commands and configuration import
nothing of Django or Django Ninja any more, so snakeboot can bind another framework without changing them.

- `snakeboot.boot`: `run`, `wsgi_application` and `asgi_application`, where an application's entry points import
  them from. `snakeboot.django_application` still has them, as the binding that `boot` hands over today.
- `snakeboot.rest` knows no web framework. An endpoint takes no `request`: it takes path, query and body parameters,
  and a parameter of type `Principal` for whom the token belongs to, like `@AuthenticationPrincipal`. The body is the
  return annotation, `response=` only when it differs; `status=` sets the status of the answer, like
  `@ResponseStatus`; `public=True` opens an endpoint, like `permitAll()`. A route takes no other option. A method that
  takes `request`, a public endpoint that asks for a `Principal` and a `Principal` without a `BearerAuthentication`
  stop the start.
- `snakeboot.rest`: `ServerSentEvents`, like Spring's `SseEmitter`. An endpoint that returns it streams
  `text/event-stream`, uncached and unbuffered, with a heartbeat comment after 15 silent seconds and an end after 30
  minutes. `ServerSentEvents.watching(read, every=..., until=..., as_event=...)` reads a value in the call, then
  sends it whenever it changed; its reads run between fresh database connections. `ServerSentEvent` data that is no
  text is the JSON a REST answer would hold.
- `snakeboot.rest`: `InvalidRequestError`, like Spring's `MethodArgumentNotValidException`: a call that does not fit its
  endpoint (a missing field, a wrong type), with one `RequestProblem` per error. An advice answers it like any error,
  and `error_answer` makes it `{"code": "invalid_request", ...}`; without such an advice the framework answers 422 its
  own way.
- `snakeboot.django_ninja`: the REST API on Django Ninja (`rest_api`, `url_patterns`, `NinjaEndpointFactory`), which
  was part of `snakeboot.rest`. `ControllerScan(...).find()` returns the checked API without building anything.
- `snakeboot.command_line`: `CommandLineRunner`, like Spring Boot's, with constructor injection and argparse.
  `add_arguments` is a classmethod and `run_command(SelfPlayCommand, arguments, program=..., build=...)` parses before
  it builds, so `--help` and a wrong argument answer at once, whatever the command depends on.
  `python -m myapp self_play --games 20` runs the one its first argument names; `help` lists them next to Django's
  commands, those of its apps (`run_lifecycle`) included, and names the program `python -m myapp`.
  `CommandLineError` stops a command with a message and status 1.
- `snakeboot.configuration`: the table `[django]` is `[server]` (`ServerProperties`, environment `SERVER__*`), with
  the same keys. `DatabaseProperties` and `CacheProperties` lost `as_django_database` and `as_django_cache`;
  `snakeboot.django_application.django_settings` converts them.
- `snakeboot.component_scan` knows no Django: `DJANGO_ENTRY_POINTS` is `DEFAULT_EXCLUDE`, and `app_configs()` and
  `models()` are gone (`classes_extending("AppConfig")` finds what they found).

Moving an application from 0.6:

| 0.6 | 0.7 |
|---|---|
| `from snakeboot.django_application import run` (and `asgi_application`, `wsgi_application`) | `from snakeboot.boot import run` |
| `def get_game(self, request: HttpRequest, game_id: str)` | `def get_game(self, game_id: str)` |
| `authenticated_principal(request)` | a parameter `player: Principal`, then `player.name` |
| `@route.get("/x", response=GameDTO)` with `-> GameDTO` | `@route.get("/x")` |
| `@route.post("/x", response={201: MoveDTO})`, `return Status(201, move)` | `@route.post("/x", status=201)`, `return move` |
| `@route.get("/x", auth=None)` | `@route.get("/x", public=True)` |
| `class BodyDTO(ninja.Schema)` | `class BodyDTO(pydantic.BaseModel)` |
| `StreamingHttpResponse(events, content_type="text/event-stream")` with `sync_to_async` reads | `-> ServerSentEvents`, `ServerSentEvents.watching(...)` |
| `@exception_handler(ninja.errors.ValidationError, status=422)` | `@exception_handler(InvalidRequestError, status=422)` |
| `class Command(BaseCommand)` with `@inject_app` and an `apps.py` for the commands | `class X(CommandLineRunner, command="...")`, no `apps.py` |
| `[django]`, `DJANGO__SECRET_KEY`, `DjangoProperties` | `[server]`, `SERVER__SECRET_KEY`, `ServerProperties` |

## 0.6.0

- `snakeboot.lifecycle`: components that start and stop with the server, like Spring's `SmartLifecycle`. A subclass
  of `Lifecycle` is a component; `ApplicationLifecycle` starts every one in phase order and stops them in reverse,
  then publishes `ApplicationReadyEvent` to the event listeners. A listener of that event that raises stops the
  start-up, as in Spring Boot.
- `snakeboot.django_application`: `asgi_application` answers uvicorn's `lifespan`, which Django's handler refuses, and
  runs the lifecycle around Django's handler; it returns a `LifecycleAsgiApplication` instead of Django's
  `ASGIHandler`. `python -m myapp run_lifecycle` runs the lifecycle without a web server until SIGTERM or SIGINT.
  Threads outside a request get their components and fresh database connections from `background_work`.
- `snakeboot.scheduling`: `@scheduled(fixed_rate=..., fixed_delay=..., initial_delay=...)`, like `@Scheduled`, on one
  thread. `[scheduling] auto_startup = false` (`SchedulingProperties`) keeps a process from running them.
- `snakeboot.rabbitmq` (extra `rabbitmq`): `@rabbit_listener` and `RabbitTemplate` on RabbitMQ through pika, like
  Spring AMQP, with the section `[rabbitmq]` (`RabbitProperties`); only an application with that section gets them.
  A listener declares its exchange, queue and binding, converts the JSON body, acknowledges on return, refuses for good
  on `RejectAndDontRequeueError` or an unreadable body, and tries another failure three times before refusing it. The
  template sends persistent JSON with publisher confirms and tries a fresh connection once.
- `snakeboot.component_scan`: `classes_marked` and `methods_marked` find what decorators marked, like Spring's
  `MethodIntrospector`; `ControllerScan` uses them, and so do the scheduler and the listeners.
- pika's own log messages start at WARNING, so a listener's connection does not fill the log.

## 0.5.2

- `snakeboot.rest`: a controller is resolved under ASGI too. Under `asgi_application` wireup's request scope is
  asynchronous and its `get` returns a coroutine, so 0.5.0 and 0.5.1 answered every call with a 500 ("The container
  gave <coroutine ...> as the BearerAuthentication"). A synchronous endpoint now resolves synchronously, as wireup's own
  class-based views do.
- The release workflow downloads the new version from TestPyPI through the JSON API of that version, not through the
  index, which the CDN may keep for ten minutes.

## 0.5.1

- `snakeboot.rest`: `class X(BearerAuthentication, component=False)` marks a base meant to be extended; it is not
  registered with the container. `JwtBearerAuthentication` is such a base, so a module that imports it to extend it
  holds one `BearerAuthentication`, not two (0.5.0 stopped such an application with
  `DuplicateServiceRegistrationError`).

## 0.5.0

- `snakeboot.oauth2` (extra `oauth2`): `JwtBearerAuthentication`, like Spring Boot's oauth2 resource server. An adapter
  that extends it accepts the signed JWT access tokens of one authorization server (Keycloak, for example): the
  issuer's public keys come from `jwks_uri` and are cached, and a token needs the right signature, `iss`, `aud` and an
  `exp` in the future; its `sub` is the principal.
- `snakeboot.configuration`: `OAuth2Properties`, the section `[oauth2]` (`issuer_uri`, `jwks_uri`, `audience`).
  `django_settings` reads it when the table is there, like `[database]` and `[cache]`, so it joins the container.
- `snakeboot.django_application`: `asgi_application(MyApplication)` for uvicorn, next to `wsgi_application`. Under
  ASGI a response streams from an async iterator, such as server-sent events, without holding a thread.

## 0.4.0

- `snakeboot.configuration`: a section is a component of the module that declares it. `@configuration_properties`
  puts a wireup provider next to the section, so the section enters the container with its module, like
  `@ConfigurationPropertiesScan`. `Configuration.injectables()` is gone.
- `snakeboot.configuration`: the configuration is read in two steps. `begin_configuration` reads the sections known
  before the container is built (`optional` ones only when their table is there) and leaves the other tables;
  `Configuration.complete` reads everything again with the sections of the container and refuses a table that no
  section claims. `load_configuration` takes both steps at once, as before. `sections_declared_in(module)` finds the
  sections a module declares.
- An application is a class marked with `@application_root`, like `@SpringBootApplication`, started with
  `run(MyApplication)` (manage.py, `python -m`) or `wsgi_application(MyApplication)` (gunicorn), like
  `SpringApplication.run`. It writes no settings.py and no urls.py: snakeboot owns Django's settings module
  (`snakeboot.django_application.settings`), so nothing can change the settings after snakeboot.
- `@application_root(base_packages=...)` names the packages of the container, like `scanBasePackages`;
  `application_package(cls)` is the package of the application, where `application.toml` lies.
- `snakeboot.django_application` (extras `configuration` and `django`): `django_settings(MyApplication)` builds every
  Django setting: `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `LOGGING`, `DATABASES` and `CACHES` from `application.toml`,
  `WIREUP` from the component scan, `INSTALLED_APPS` from the Django `AppConfig`s in the component scan, and Django's
  defaults for the rest. When Django starts, the app reads the sections of the container and, with a database,
  installs `DjangoAtomicTransactionManager` for `@transactional`. A model outside every app stops the start.
- `snakeboot.django_application`: a `DjangoConfigurer` in the component scan or next to the application class adds
  Django apps (`installed_apps`) and middleware (`middleware`, between wireup's and CommonMiddleware), like a
  `WebMvcConfigurer`; snakeboot finds it by reading the source, like an `AppConfig`.
- `snakeboot.rest`: an adapter that extends `BearerAuthentication` is a component of the container, like a
  `SecurityFilterChain` bean; with one in the component scan, every endpoint needs a bearer token it accepts.
- `snakeboot.component_scan`: `ComponentScan.classes_extending(base)` lists the classes written as subclasses of
  `base`, by reading the source.
- `snakeboot.openapi` (standard library only): `@openapi_definition(title, version, description)` describes the
  API, like springdoc's `@OpenAPIDefinition`. `snakeboot.rest`: `rest_api(MyApplication)` builds it, and `snakeboot.rest.urls` serves it under `/api/`, next
  to `/health` (`{"status": "ok", "service": "<package>"}`).
- `snakeboot.component_scan`: `ComponentScan.app_configs()` and `ComponentScan.models()` list the Django `AppConfig`s
  and models under the base packages, by reading the source: nothing is imported, so settings can use them.
- `snakeboot.rest`: `ControllerScan(component_scan).add_to(api)` replaces `RestControllerMounter().mount(api, scan=...)`
  and `RestControllerScanner`. It finds the controllers and advices in the modules of the component scan, the same
  modules that fill the container, instead of scanning packages a second time. `MountedRestComponents` is now
  `ScannedControllers`.
- `snakeboot.configuration`: extending `Section` is the contract, as 0.3.0 documented, and it is checked by class.
  `@configuration_properties` marks only a `Section` (also in its type), and `load_configuration` refuses a nested
  model that does not extend `Section`, even when it is frozen and refuses unknown keys, and a `Section` that changes
  its `model_config`. That no field has a default stays a separate rule of `load_configuration`.

## 0.3.0

- `snakeboot.configuration`: `Section`, the base class of every configuration model (frozen, unknown keys refused),
  so a model no longer repeats `model_config`; the error for a model that is not a `Section` says so.
- `DatabaseProperties` (`[database]`, a PostgreSQL database, `as_django_database()`) and `CacheProperties`
  (`[cache]`, Redis, `as_django_cache()`) next to `DjangoProperties`: the sections Django itself needs, so that
  an application declares only the sections of its own contexts.

## 0.2.0

- Add `snakeboot.configuration` (extra `configuration`, Pydantic Settings): `@configuration_properties`
  binds a Pydantic model to a table of `application.toml`; `load_configuration` reads that file, the
  profile named by `SNAKEBOOT_PROFILE` (`application-<profile>.toml`) and environment variables
  `SECTION__KEY__SUBKEY`, and nothing else; `Configuration.injectables()` hands every section to wireup
  by its type. `DjangoProperties` is the section `[django]`.
- The start stops on a default in code, a model that ignores unknown keys or is mutable, an unknown key
  or table, a missing file and a missing or invalid value.

## 0.1.2

First release on PyPI. The library is the same as 0.1.0; only the release pipeline changed.

- Release pipeline: `astral-sh/setup-uv` is pinned to its full version (`v10.3.2`); since v8 it publishes
  no major-version tags such as `v10`, so the 0.1.1 release could not start.

## 0.1.1

Never published: its release could not resolve `astral-sh/setup-uv@v10`.

- Release pipeline: the smoke test downloads from TestPyPI with pip on Python 3.13 (on an older Python,
  pip skips snakeboot because of `Requires-Python >= 3.13`); publishing skips files already on the index,
  so a release can be re-run. GitHub Actions updated (checkout v7, setup-uv v10, upload-artifact v7,
  download-artifact v8).

## 0.1.0

Published on TestPyPI only: its release stopped at the smoke test, before PyPI.

- `snakeboot.transaction`: `@transactional` (refuses `async def`), `after_commit` (robust), `TransactionManager`,
  `TransactionManagerRegistry`.
- `snakeboot.component_scan`: `@application_root`, `ComponentScan`; Django entry points skipped by default,
  the event publisher added through auto-configuration.
- `snakeboot.events`: `ApplicationEventPublisher` (valid without listeners), `@application_event_listener`,
  `@event_listener`, `@transactional_event_listener`.
- `snakeboot.rest`: singleton `@rest_controller` classes, `@route`, `@rest_controller_advice`,
  `@exception_handler`, `error_answer`; ambiguous mappings stop the start-up.
- `snakeboot.django`: `DjangoAtomicTransactionManager`.
- `snakeboot.testing`: `RecordingTransactionManager`, `declared_classes`.
