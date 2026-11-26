# Concurrent checkout test

Use two independent DBeaver connections or sessions to the same database, both as the database owner. Run the following only after the demonstration data is initialized. Do not run while other users are using the database. All transactions are rolled back.

## Session A

```sql
BEGIN;
SELECT record_sale((SELECT user_id FROM user_account WHERE username='employee'), NULL,
  jsonb_build_array(jsonb_build_object('volume_id',9,'quantity',(SELECT stock_quantity FROM volume WHERE volume_id=9))));
-- Leave this transaction open for the moment.
```

## Session B

```sql
BEGIN;
SELECT record_sale((SELECT user_id FROM user_account WHERE username='employee2'), NULL,
  '[{"volume_id":9,"quantity":1}]');
-- This statement should wait while session A owns the inventory row lock.
```

## Back in session A

```sql
ROLLBACK;
```

Session B should now succeed, since session A's inventory update was rolled back. Roll back B, too:

```sql
ROLLBACK;
```

To test a committed shortage without altering the demonstration database permanently, perform the same scenario in a disposable clone of the database. Commit session A instead of rolling it back. Session B must then fail with insufficient stock (SQLSTATE 23514 under READ COMMITTED). Roll back session B. Do not commit test sales in the main demonstration database. Under stronger isolation or a deadlock, PostgreSQL may instead reject a transaction with a serialization or deadlock error; the application should roll back and offer a retry.
