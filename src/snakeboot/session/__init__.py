"""Sign-in sessions kept in the application's database, like Spring Session JDBC: snakeboot's own table, through data.

With `[server.session]` the web binding keeps the session of every browser in a `SessionRepository`: the table
`snakeboot_session` (`session_record`) when the application has `[database]`, so a session outlives a restart and every
process sees it, and the memory of the process without one (`session_injectable`). An application never names this
package; `snakeboot.boot` adds its modules to the container.
"""
