-- Demonstration catalogue. Publication, pricing, inventory and customer details are illustrative.
-- Run once against a database that has not yet been populated.
BEGIN;
SET LOCAL search_path TO public;
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM work) OR EXISTS (SELECT 1 FROM contributor) OR EXISTS (SELECT 1 FROM category)
       OR EXISTS (SELECT 1 FROM publisher) OR EXISTS (SELECT 1 FROM customer) OR EXISTS (SELECT 1 FROM user_account)
       OR EXISTS (SELECT 1 FROM edition) OR EXISTS (SELECT 1 FROM sale) THEN
        RAISE EXCEPTION 'Demonstration data requires empty tables';
    END IF;
END; $$;
INSERT INTO work(work_id,original_title,alternative_title,description,original_language,learning_level) VALUES
(1,'تَفْسِيرُ ٱبْنِ كَثِيرٍ','Tafsir Ibn Kathir','Quranic commentary','Arabic','advanced'),
(2,'ٱلْأَرْبَعُونَ ٱلنَّوَوِيَّةُ','Forty Hadith','Collection of hadith','Arabic','beginner'),
(3,'رِيَاضُ ٱلصَّالِحِينَ','Riyad al-Salihin','Hadith collection on ethics and practice','Arabic','intermediate'),
(4,'ٱلْآجُرُّومِيَّةُ','Al-Ajurrumiyya','Introductory Arabic grammar','Arabic','beginner');
INSERT INTO contributor(contributor_id,full_name,alternative_name) VALUES
(1,'Ibn Kathir','ٱبْنُ كَثِيرٍ'),(2,'Al-Nawawi','ٱلنَّوَوِيُّ'),(3,'Ibn Ajurrum','ٱبْنُ آجُرُّومَ'),
(4,'Demo Translator A',NULL),(5,'Demo Editor B',NULL);
INSERT INTO category(category_id,name_en,name_ar) VALUES
(1,'Tafsir','ٱلتَّفْسِيرُ'),(2,'Hadith','ٱلْحَدِيثُ'),(3,'Ethics','ٱلْأَخْلَاقُ'),(4,'Arabic Language','ٱللُّغَةُ ٱلْعَرَبِيَّةُ');
INSERT INTO publisher(publisher_id,publisher_name,country) VALUES
(1,'Demo Heritage Press','Türkiye'),(2,'Demo Knowledge Press','United Kingdom'),(3,'Demo Arabic Studies Press','Jordan');
INSERT INTO customer(customer_id,full_name,email) VALUES
(1,'Demo Customer One','customer1@example.invalid'),(2,'Demo Customer Two','customer2@example.invalid'),(3,'Demo Customer Three',NULL);
INSERT INTO user_account(username,password_hash,display_name,role) VALUES
('admin', 'pbkdf2:sha256:600000$651aa0accb9833b4$55fc0f8a6ae6f61eb1e83a95e9d7d96dcbf15df7a8a76d30b63b2157e59ac17d', 'Demo Administrator', 'administrator'),
('employee', 'pbkdf2:sha256:600000$610ac31abd054c4b$96653d930cbc018f12e2f2f9c6712f7cd86b7e2f13fe0751d959c97717134db0', 'Demo Sales Employee', 'sales_employee'),
('employee2', 'pbkdf2:sha256:600000$8f32a4fc95835484$cdafe3b00775fb74c2e1dc15c571b1c3b75415cbc6f0908bea55391580d47254', 'Demo Sales Employee 2', 'sales_employee');
INSERT INTO work_contributor VALUES (1,1,'author'),(2,2,'author'),(3,2,'author'),(4,3,'author');
INSERT INTO work_category VALUES (1,1),(2,2),(3,2),(3,3),(4,4);
INSERT INTO edition(edition_id,work_id,publisher_id,published_title,publication_language,publication_year,edition_designation,format,expected_volume_count) VALUES
(1,1,1,'Tafsir Ibn Kathir - Demo Arabic Edition','Arabic',2023,'Demo edition','hardcover',3),
(2,1,2,'Tafsir Ibn Kathir - Demo English Edition','English',2024,'Demo edition','hardcover',3),
(3,2,2,'Forty Hadith - Demo English Edition','English',2024,'Demo edition','paperback',1),
(4,3,1,'Riyad al-Salihin - Demo Turkish Edition','Turkish',2025,'Demo edition','paperback',2),
(5,4,3,'Al-Ajurrumiyya - Demo Arabic Edition','Arabic',2023,'Demo edition','paperback',1);
INSERT INTO edition_contributor VALUES (2,4,'translator'),(2,4,'editor'),(3,5,'editor'),(4,4,'translator');
INSERT INTO volume(volume_id,edition_id,volume_number,volume_title,selling_price,stock_quantity) VALUES
(1,1,1,'Volume 1',350,8),(2,1,2,'Volume 2',350,6),(3,1,3,'Volume 3',350,4),
(4,2,1,'Volume 1',450,4),(5,2,2,'Volume 2',450,0),
(6,3,1,NULL,120,15),(7,4,1,'Volume 1',200,5),(8,4,2,'Volume 2',200,3),
(9,5,1,NULL,90,2);
-- Advance identity sequences after inserting explicit demonstration identifiers.
SELECT setval(pg_get_serial_sequence('work','work_id'),(SELECT max(work_id) FROM work));
SELECT setval(pg_get_serial_sequence('contributor','contributor_id'),(SELECT max(contributor_id) FROM contributor));
SELECT setval(pg_get_serial_sequence('category','category_id'),(SELECT max(category_id) FROM category));
SELECT setval(pg_get_serial_sequence('publisher','publisher_id'),(SELECT max(publisher_id) FROM publisher));
SELECT setval(pg_get_serial_sequence('customer','customer_id'),(SELECT max(customer_id) FROM customer));
SELECT setval(pg_get_serial_sequence('edition','edition_id'),(SELECT max(edition_id) FROM edition));
SELECT setval(pg_get_serial_sequence('volume','volume_id'),(SELECT max(volume_id) FROM volume));
-- Record sample sales using the same transaction function as the application.
SELECT record_sale((SELECT user_id FROM user_account WHERE username='employee'),1,'[{"volume_id":6,"quantity":2}]','[{"edition_id":1,"quantity":1}]');
SELECT record_sale((SELECT user_id FROM user_account WHERE username='admin'),2,'[{"volume_id":7,"quantity":1},{"volume_id":8,"quantity":1}]');
SELECT record_sale((SELECT user_id FROM user_account WHERE username='employee2'),NULL,'[{"volume_id":6,"quantity":1}]');
COMMIT;
