\set ON_ERROR_STOP on
BEGIN;
\d+ public.loyalty_session_events
DO $test$
DECLARE
  row_data public.loyalty_session_events%ROWTYPE;
  col text;
  constraint_name_seen text;
BEGIN
  INSERT INTO public.loyalty_session_events
    (session_id,sales_org,username,customer_code,loyalty_order_type,event_type,status)
  VALUES ('test','MY','tester','synthetic','ACCRUAL_ONLY','CLOSE_SESSION','PENDING')
  RETURNING * INTO row_data;
  IF row_data.id IS NULL OR row_data.created_at IS DISTINCT FROM now()
     OR row_data.updated_at IS DISTINCT FROM now() OR row_data.effects IS NOT NULL
  THEN RAISE EXCEPTION 'unexpected defaults'; END IF;
  INSERT INTO public.loyalty_session_events
    (session_id,sales_org,username,customer_code,loyalty_order_type,event_type,status,
     raw_loyalty_request_payload,raw_loyalty_session_response,effects)
  SELECT 'test','MY','tester','synthetic','REDEMPTION','ADJUSTMENT',s,
     '{"request":1}','{"response":2}','[{"points":3}]'
  FROM unnest(ARRAY['SUCCEEDED','FAILED','CANCELLING','CANCELLED']) s;
  IF (SELECT count(*) FROM public.loyalty_session_events WHERE session_id='test'
    AND effects #>> '{0,points}'='3' AND raw_loyalty_request_payload->>'request'='1'
    AND raw_loyalty_session_response->>'response'='2') <> 4
  THEN RAISE EXCEPTION 'JSONB verification failed'; END IF;
  RAISE NOTICE 'PASS defaults, repeated session, JSONB, both order/event types, all five statuses';
  FOREACH col IN ARRAY ARRAY['loyalty_order_type','event_type','status'] LOOP
    BEGIN
      EXECUTE format('UPDATE public.loyalty_session_events SET %I = ''INVALID''',col);
      RAISE EXCEPTION 'invalid % accepted',col;
    EXCEPTION WHEN check_violation THEN
      GET STACKED DIAGNOSTICS constraint_name_seen = CONSTRAINT_NAME;
      RAISE NOTICE 'PASS rejected invalid % via %',col,constraint_name_seen;
    END;
  END LOOP;
  BEGIN
    UPDATE public.loyalty_session_events SET session_id=NULL;
    RAISE EXCEPTION 'NULL accepted';
  EXCEPTION WHEN not_null_violation THEN RAISE NOTICE 'PASS required session_id'; END;
  IF NOT EXISTS (SELECT FROM pg_indexes WHERE schemaname='public'
    AND tablename='loyalty_session_events' AND indexname='idx_loyalty_session_events_session_id'
    AND indexdef LIKE '%btree (session_id)') THEN RAISE EXCEPTION 'missing index'; END IF;
  RAISE NOTICE 'PASS session_id index';
END $test$;
ROLLBACK;
SELECT count(*) AS remaining_test_rows FROM public.loyalty_session_events;
