-- ============================================================================
-- 02_create_sequences.sql
-- Purpose: Create Oracle sequences for surrogate keys and ETL audit logging.
-- ============================================================================

CREATE SEQUENCE SEQ_GRADE_KEY
    START WITH 1
    INCREMENT BY 1
    NOCACHE
    NOCYCLE;

CREATE SEQUENCE SEQ_PURPOSE_KEY
    START WITH 1
    INCREMENT BY 1
    NOCACHE
    NOCYCLE;

CREATE SEQUENCE SEQ_EMPLOYMENT_KEY
    START WITH 1
    INCREMENT BY 1
    NOCACHE
    NOCYCLE;

CREATE SEQUENCE SEQ_LOAN_STATUS_KEY
    START WITH 1
    INCREMENT BY 1
    NOCACHE
    NOCYCLE;

CREATE SEQUENCE SEQ_HOME_OWNERSHIP_KEY
    START WITH 1
    INCREMENT BY 1
    NOCACHE
    NOCYCLE;

CREATE SEQUENCE SEQ_LOAD_LOG_ID
    START WITH 1
    INCREMENT BY 1
    CACHE 20
    NOCYCLE;

