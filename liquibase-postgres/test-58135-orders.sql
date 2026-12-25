\set ON_ERROR_STOP on
BEGIN;
DO $test$
BEGIN
  IF NOT EXISTS (
    SELECT FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = 'order_headers'
      AND column_name = 'loyalty_session_id' AND is_nullable = 'YES'
      AND data_type = 'character varying' AND character_maximum_length = 128
      AND column_default IS NULL
  ) THEN RAISE EXCEPTION 'Expected nullable VARCHAR(128) with no default'; END IF;

  INSERT INTO public.order_headers ("orderNumber") VALUES ('TEST-58135-0');
  IF NOT EXISTS (SELECT FROM public.order_headers
                 WHERE "orderNumber" = 'TEST-58135-0' AND loyalty_session_id IS NULL)
  THEN RAISE EXCEPTION 'Expected NULL for non-loyalty order'; END IF;
  RAISE NOTICE 'PASS nullable VARCHAR(128), non-loyalty order defaults to NULL';

  INSERT INTO public.order_headers ("orderNumber", loyalty_session_id)
  VALUES ('TEST-58135-1', repeat('x',128)), ('TEST-58135-2', repeat('x',128));
  INSERT INTO public.loyalty_session_events
    (session_id,sales_org,username,customer_code,loyalty_order_type,event_type,status)
  VALUES (repeat('x',128),'MY','tester','synthetic','ACCRUAL_ONLY','CLOSE_SESSION','SUCCEEDED'),
         (repeat('x',128),'MY','tester','synthetic','ACCRUAL_ONLY','ADJUSTMENT','SUCCEEDED');
  IF (SELECT count(*) FROM public.order_headers h
      JOIN public.loyalty_session_events e ON h.loyalty_session_id = e.session_id
      WHERE h."orderNumber" IN ('TEST-58135-0','TEST-58135-1','TEST-58135-2')) <> 4
  THEN RAISE EXCEPTION 'Unexpected session join count'; END IF;
  RAISE NOTICE 'PASS two split orders share a 128-character ID and each matches both events';
END $test$;
ROLLBACK;
