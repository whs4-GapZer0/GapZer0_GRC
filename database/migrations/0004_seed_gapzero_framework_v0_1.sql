-- Generated mechanically from the user-supplied GapZer0 Framework v0.1 workbook.
-- Source SHA-256: 6b1007c518d162e6de3f5d7f23c97281551d73e3af2b231c7cff3653da553895
-- The workbook has 121 distinct controls: 76 Common, 30 Enhancement, and 15 Local.

INSERT INTO catalog.frameworks (id, framework_key, title, authority, source_license_note)
VALUES ('040000000001', 'gapzero-framework', 'GapZer0 Framework', 'GapZer0', 'Imported from the project-provided Framework v0.1 control catalog.')
ON CONFLICT (id) DO NOTHING;

INSERT INTO catalog.framework_releases (id, framework_id, version, content_digest, change_summary, status, published_at)
VALUES ('050000000001', '040000000001', '0.1', '6b1007c518d162e6de3f5d7f23c97281551d73e3af2b231c7cff3653da553895', 'Initial Framework v0.1 control catalog import.', 'published', now())
ON CONFLICT (id) DO NOTHING;

INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000001', '050000000001', 'ISMS-P', '1.1.1', '1.1.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000002', '050000000001', 'ISMS-P', '1.1.2', '1.1.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000003', '050000000001', 'ISMS-P', '1.1.3', '1.1.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000004', '050000000001', 'ISMS-P', '1.1.4', '1.1.4') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000005', '050000000001', 'ISMS-P', '1.1.5', '1.1.5') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000006', '050000000001', 'ISMS-P', '1.1.6', '1.1.6') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000007', '050000000001', 'ISMS-P', '1.2.1', '1.2.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000008', '050000000001', 'ISMS-P', '1.2.2', '1.2.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000009', '050000000001', 'ISMS-P', '1.2.3', '1.2.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000010', '050000000001', 'ISMS-P', '1.2.4', '1.2.4') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000011', '050000000001', 'ISMS-P', '1.3.1', '1.3.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000012', '050000000001', 'ISMS-P', '1.3.2', '1.3.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000013', '050000000001', 'ISMS-P', '1.3.3', '1.3.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000014', '050000000001', 'ISMS-P', '1.4.1', '1.4.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000015', '050000000001', 'ISMS-P', '1.4.2', '1.4.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000016', '050000000001', 'ISMS-P', '1.4.3', '1.4.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000017', '050000000001', 'ISMS-P', '2.1.1', '2.1.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000018', '050000000001', 'ISMS-P', '2.1.2', '2.1.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000019', '050000000001', 'ISMS-P', '2.1.3', '2.1.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000020', '050000000001', 'ISMS-P', '2.10.1', '2.10.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000021', '050000000001', 'ISMS-P', '2.10.2', '2.10.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000022', '050000000001', 'ISMS-P', '2.10.3', '2.10.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000023', '050000000001', 'ISMS-P', '2.10.4', '2.10.4') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000024', '050000000001', 'ISMS-P', '2.10.5', '2.10.5') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000025', '050000000001', 'ISMS-P', '2.10.6', '2.10.6') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000026', '050000000001', 'ISMS-P', '2.10.7', '2.10.7') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000027', '050000000001', 'ISMS-P', '2.10.8', '2.10.8') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000028', '050000000001', 'ISMS-P', '2.10.9', '2.10.9') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000029', '050000000001', 'ISMS-P', '2.11.1', '2.11.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000030', '050000000001', 'ISMS-P', '2.11.2', '2.11.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000031', '050000000001', 'ISMS-P', '2.11.3', '2.11.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000032', '050000000001', 'ISMS-P', '2.11.4', '2.11.4') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000033', '050000000001', 'ISMS-P', '2.11.5', '2.11.5') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000034', '050000000001', 'ISMS-P', '2.12.1', '2.12.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000035', '050000000001', 'ISMS-P', '2.12.2', '2.12.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000036', '050000000001', 'ISMS-P', '2.2.1', '2.2.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000037', '050000000001', 'ISMS-P', '2.2.2', '2.2.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000038', '050000000001', 'ISMS-P', '2.2.3', '2.2.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000039', '050000000001', 'ISMS-P', '2.2.4', '2.2.4') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000040', '050000000001', 'ISMS-P', '2.2.5', '2.2.5') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000041', '050000000001', 'ISMS-P', '2.2.6', '2.2.6') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000042', '050000000001', 'ISMS-P', '2.3.1', '2.3.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000043', '050000000001', 'ISMS-P', '2.3.2', '2.3.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000044', '050000000001', 'ISMS-P', '2.3.3', '2.3.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000045', '050000000001', 'ISMS-P', '2.3.4', '2.3.4') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000046', '050000000001', 'ISMS-P', '2.4.1', '2.4.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000047', '050000000001', 'ISMS-P', '2.4.2', '2.4.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000048', '050000000001', 'ISMS-P', '2.4.3', '2.4.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000049', '050000000001', 'ISMS-P', '2.4.4', '2.4.4') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000050', '050000000001', 'ISMS-P', '2.4.5', '2.4.5') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000051', '050000000001', 'ISMS-P', '2.4.6', '2.4.6') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000052', '050000000001', 'ISMS-P', '2.4.7', '2.4.7') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000053', '050000000001', 'ISMS-P', '2.5.1', '2.5.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000054', '050000000001', 'ISMS-P', '2.5.2', '2.5.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000055', '050000000001', 'ISMS-P', '2.5.3', '2.5.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000056', '050000000001', 'ISMS-P', '2.5.4', '2.5.4') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000057', '050000000001', 'ISMS-P', '2.5.5', '2.5.5') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000058', '050000000001', 'ISMS-P', '2.5.6', '2.5.6') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000059', '050000000001', 'ISMS-P', '2.6.1', '2.6.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000060', '050000000001', 'ISMS-P', '2.6.2', '2.6.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000061', '050000000001', 'ISMS-P', '2.6.3', '2.6.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000062', '050000000001', 'ISMS-P', '2.6.4', '2.6.4') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000063', '050000000001', 'ISMS-P', '2.6.5', '2.6.5') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000064', '050000000001', 'ISMS-P', '2.6.6', '2.6.6') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000065', '050000000001', 'ISMS-P', '2.6.7', '2.6.7') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000066', '050000000001', 'ISMS-P', '2.7.1', '2.7.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000067', '050000000001', 'ISMS-P', '2.7.2', '2.7.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000068', '050000000001', 'ISMS-P', '2.8.1', '2.8.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000069', '050000000001', 'ISMS-P', '2.8.2', '2.8.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000070', '050000000001', 'ISMS-P', '2.8.3', '2.8.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000071', '050000000001', 'ISMS-P', '2.8.4', '2.8.4') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000072', '050000000001', 'ISMS-P', '2.8.5', '2.8.5') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000073', '050000000001', 'ISMS-P', '2.8.6', '2.8.6') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000074', '050000000001', 'ISMS-P', '2.9.1', '2.9.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000075', '050000000001', 'ISMS-P', '2.9.2', '2.9.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000076', '050000000001', 'ISMS-P', '2.9.3', '2.9.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000077', '050000000001', 'ISMS-P', '2.9.4', '2.9.4') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000078', '050000000001', 'ISMS-P', '2.9.5', '2.9.5') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000079', '050000000001', 'ISMS-P', '2.9.6', '2.9.6') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000080', '050000000001', 'ISMS-P', '2.9.7', '2.9.7') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000081', '050000000001', 'ISMS-P', '3.1.1', '3.1.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000082', '050000000001', 'ISMS-P', '3.1.2', '3.1.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000083', '050000000001', 'ISMS-P', '3.1.3', '3.1.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000084', '050000000001', 'ISMS-P', '3.1.4', '3.1.4') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000085', '050000000001', 'ISMS-P', '3.1.5', '3.1.5') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000086', '050000000001', 'ISMS-P', '3.1.6', '3.1.6') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000087', '050000000001', 'ISMS-P', '3.1.7', '3.1.7') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000088', '050000000001', 'ISMS-P', '3.2.1', '3.2.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000089', '050000000001', 'ISMS-P', '3.2.2', '3.2.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000090', '050000000001', 'ISMS-P', '3.2.3', '3.2.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000091', '050000000001', 'ISMS-P', '3.2.4', '3.2.4') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000092', '050000000001', 'ISMS-P', '3.2.5', '3.2.5') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000093', '050000000001', 'ISMS-P', '3.3.1', '3.3.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000094', '050000000001', 'ISMS-P', '3.3.2', '3.3.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000095', '050000000001', 'ISMS-P', '3.3.3', '3.3.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000096', '050000000001', 'ISMS-P', '3.3.4', '3.3.4') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000097', '050000000001', 'ISMS-P', '3.4.1', '3.4.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000098', '050000000001', 'ISMS-P', '3.4.2', '3.4.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000099', '050000000001', 'ISMS-P', '3.5.1', '3.5.1') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000100', '050000000001', 'ISMS-P', '3.5.2', '3.5.2') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000101', '050000000001', 'ISMS-P', '3.5.3', '3.5.3') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000102', '050000000001', 'NIST CSF 2.0', 'DE.AE-02', 'DE.AE-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000103', '050000000001', 'NIST CSF 2.0', 'DE.AE-03', 'DE.AE-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000104', '050000000001', 'NIST CSF 2.0', 'DE.AE-04', 'DE.AE-04') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000105', '050000000001', 'NIST CSF 2.0', 'DE.AE-06', 'DE.AE-06') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000106', '050000000001', 'NIST CSF 2.0', 'DE.AE-07', 'DE.AE-07') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000107', '050000000001', 'NIST CSF 2.0', 'DE.AE-08', 'DE.AE-08') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000108', '050000000001', 'NIST CSF 2.0', 'DE.CM-01', 'DE.CM-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000109', '050000000001', 'NIST CSF 2.0', 'DE.CM-02', 'DE.CM-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000110', '050000000001', 'NIST CSF 2.0', 'DE.CM-03', 'DE.CM-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000111', '050000000001', 'NIST CSF 2.0', 'DE.CM-06', 'DE.CM-06') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000112', '050000000001', 'NIST CSF 2.0', 'DE.CM-09', 'DE.CM-09') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000113', '050000000001', 'NIST CSF 2.0', 'GV.OC-01', 'GV.OC-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000114', '050000000001', 'NIST CSF 2.0', 'GV.OC-02', 'GV.OC-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000115', '050000000001', 'NIST CSF 2.0', 'GV.OC-03', 'GV.OC-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000116', '050000000001', 'NIST CSF 2.0', 'GV.OC-04', 'GV.OC-04') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000117', '050000000001', 'NIST CSF 2.0', 'GV.OC-05', 'GV.OC-05') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000118', '050000000001', 'NIST CSF 2.0', 'GV.OV-01', 'GV.OV-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000119', '050000000001', 'NIST CSF 2.0', 'GV.OV-02', 'GV.OV-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000120', '050000000001', 'NIST CSF 2.0', 'GV.OV-03', 'GV.OV-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000121', '050000000001', 'NIST CSF 2.0', 'GV.PO-01', 'GV.PO-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000122', '050000000001', 'NIST CSF 2.0', 'GV.PO-02', 'GV.PO-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000123', '050000000001', 'NIST CSF 2.0', 'GV.RM-01', 'GV.RM-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000124', '050000000001', 'NIST CSF 2.0', 'GV.RM-02', 'GV.RM-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000125', '050000000001', 'NIST CSF 2.0', 'GV.RM-03', 'GV.RM-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000126', '050000000001', 'NIST CSF 2.0', 'GV.RM-04', 'GV.RM-04') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000127', '050000000001', 'NIST CSF 2.0', 'GV.RM-05', 'GV.RM-05') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000128', '050000000001', 'NIST CSF 2.0', 'GV.RM-06', 'GV.RM-06') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000129', '050000000001', 'NIST CSF 2.0', 'GV.RM-07', 'GV.RM-07') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000130', '050000000001', 'NIST CSF 2.0', 'GV.RR-01', 'GV.RR-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000131', '050000000001', 'NIST CSF 2.0', 'GV.RR-02', 'GV.RR-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000132', '050000000001', 'NIST CSF 2.0', 'GV.RR-03', 'GV.RR-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000133', '050000000001', 'NIST CSF 2.0', 'GV.RR-04', 'GV.RR-04') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000134', '050000000001', 'NIST CSF 2.0', 'GV.SC-01', 'GV.SC-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000135', '050000000001', 'NIST CSF 2.0', 'GV.SC-02', 'GV.SC-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000136', '050000000001', 'NIST CSF 2.0', 'GV.SC-03', 'GV.SC-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000137', '050000000001', 'NIST CSF 2.0', 'GV.SC-04', 'GV.SC-04') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000138', '050000000001', 'NIST CSF 2.0', 'GV.SC-05', 'GV.SC-05') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000139', '050000000001', 'NIST CSF 2.0', 'GV.SC-06', 'GV.SC-06') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000140', '050000000001', 'NIST CSF 2.0', 'GV.SC-07', 'GV.SC-07') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000141', '050000000001', 'NIST CSF 2.0', 'GV.SC-08', 'GV.SC-08') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000142', '050000000001', 'NIST CSF 2.0', 'GV.SC-09', 'GV.SC-09') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000143', '050000000001', 'NIST CSF 2.0', 'GV.SC-10', 'GV.SC-10') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000144', '050000000001', 'NIST CSF 2.0', 'ID.AM-01', 'ID.AM-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000145', '050000000001', 'NIST CSF 2.0', 'ID.AM-02', 'ID.AM-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000146', '050000000001', 'NIST CSF 2.0', 'ID.AM-03', 'ID.AM-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000147', '050000000001', 'NIST CSF 2.0', 'ID.AM-04', 'ID.AM-04') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000148', '050000000001', 'NIST CSF 2.0', 'ID.AM-05', 'ID.AM-05') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000149', '050000000001', 'NIST CSF 2.0', 'ID.AM-07', 'ID.AM-07') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000150', '050000000001', 'NIST CSF 2.0', 'ID.AM-08', 'ID.AM-08') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000151', '050000000001', 'NIST CSF 2.0', 'ID.IM-01', 'ID.IM-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000152', '050000000001', 'NIST CSF 2.0', 'ID.IM-02', 'ID.IM-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000153', '050000000001', 'NIST CSF 2.0', 'ID.IM-03', 'ID.IM-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000154', '050000000001', 'NIST CSF 2.0', 'ID.IM-04', 'ID.IM-04') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000155', '050000000001', 'NIST CSF 2.0', 'ID.RA-01', 'ID.RA-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000156', '050000000001', 'NIST CSF 2.0', 'ID.RA-02', 'ID.RA-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000157', '050000000001', 'NIST CSF 2.0', 'ID.RA-03', 'ID.RA-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000158', '050000000001', 'NIST CSF 2.0', 'ID.RA-04', 'ID.RA-04') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000159', '050000000001', 'NIST CSF 2.0', 'ID.RA-05', 'ID.RA-05') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000160', '050000000001', 'NIST CSF 2.0', 'ID.RA-06', 'ID.RA-06') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000161', '050000000001', 'NIST CSF 2.0', 'ID.RA-07', 'ID.RA-07') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000162', '050000000001', 'NIST CSF 2.0', 'ID.RA-08', 'ID.RA-08') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000163', '050000000001', 'NIST CSF 2.0', 'ID.RA-09', 'ID.RA-09') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000164', '050000000001', 'NIST CSF 2.0', 'ID.RA-10', 'ID.RA-10') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000165', '050000000001', 'NIST CSF 2.0', 'PR.AA-01', 'PR.AA-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000166', '050000000001', 'NIST CSF 2.0', 'PR.AA-02', 'PR.AA-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000167', '050000000001', 'NIST CSF 2.0', 'PR.AA-03', 'PR.AA-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000168', '050000000001', 'NIST CSF 2.0', 'PR.AA-04', 'PR.AA-04') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000169', '050000000001', 'NIST CSF 2.0', 'PR.AA-05', 'PR.AA-05') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000170', '050000000001', 'NIST CSF 2.0', 'PR.AA-06', 'PR.AA-06') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000171', '050000000001', 'NIST CSF 2.0', 'PR.AT-01', 'PR.AT-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000172', '050000000001', 'NIST CSF 2.0', 'PR.AT-02', 'PR.AT-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000173', '050000000001', 'NIST CSF 2.0', 'PR.DS-01', 'PR.DS-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000174', '050000000001', 'NIST CSF 2.0', 'PR.DS-02', 'PR.DS-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000175', '050000000001', 'NIST CSF 2.0', 'PR.DS-10', 'PR.DS-10') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000176', '050000000001', 'NIST CSF 2.0', 'PR.DS-11', 'PR.DS-11') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000177', '050000000001', 'NIST CSF 2.0', 'PR.IR-01', 'PR.IR-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000178', '050000000001', 'NIST CSF 2.0', 'PR.IR-02', 'PR.IR-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000179', '050000000001', 'NIST CSF 2.0', 'PR.IR-03', 'PR.IR-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000180', '050000000001', 'NIST CSF 2.0', 'PR.IR-04', 'PR.IR-04') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000181', '050000000001', 'NIST CSF 2.0', 'PR.PS-01', 'PR.PS-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000182', '050000000001', 'NIST CSF 2.0', 'PR.PS-02', 'PR.PS-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000183', '050000000001', 'NIST CSF 2.0', 'PR.PS-03', 'PR.PS-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000184', '050000000001', 'NIST CSF 2.0', 'PR.PS-04', 'PR.PS-04') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000185', '050000000001', 'NIST CSF 2.0', 'PR.PS-05', 'PR.PS-05') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000186', '050000000001', 'NIST CSF 2.0', 'PR.PS-06', 'PR.PS-06') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000187', '050000000001', 'NIST CSF 2.0', 'RC.CO-03', 'RC.CO-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000188', '050000000001', 'NIST CSF 2.0', 'RC.CO-04', 'RC.CO-04') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000189', '050000000001', 'NIST CSF 2.0', 'RC.RP-01', 'RC.RP-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000190', '050000000001', 'NIST CSF 2.0', 'RC.RP-02', 'RC.RP-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000191', '050000000001', 'NIST CSF 2.0', 'RC.RP-03', 'RC.RP-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000192', '050000000001', 'NIST CSF 2.0', 'RC.RP-04', 'RC.RP-04') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000193', '050000000001', 'NIST CSF 2.0', 'RC.RP-05', 'RC.RP-05') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000194', '050000000001', 'NIST CSF 2.0', 'RC.RP-06', 'RC.RP-06') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000195', '050000000001', 'NIST CSF 2.0', 'RS.AN-03', 'RS.AN-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000196', '050000000001', 'NIST CSF 2.0', 'RS.AN-06', 'RS.AN-06') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000197', '050000000001', 'NIST CSF 2.0', 'RS.AN-07', 'RS.AN-07') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000198', '050000000001', 'NIST CSF 2.0', 'RS.AN-08', 'RS.AN-08') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000199', '050000000001', 'NIST CSF 2.0', 'RS.CO-02', 'RS.CO-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000200', '050000000001', 'NIST CSF 2.0', 'RS.CO-03', 'RS.CO-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000201', '050000000001', 'NIST CSF 2.0', 'RS.MA-01', 'RS.MA-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000202', '050000000001', 'NIST CSF 2.0', 'RS.MA-02', 'RS.MA-02') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000203', '050000000001', 'NIST CSF 2.0', 'RS.MA-03', 'RS.MA-03') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000204', '050000000001', 'NIST CSF 2.0', 'RS.MA-04', 'RS.MA-04') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000205', '050000000001', 'NIST CSF 2.0', 'RS.MA-05', 'RS.MA-05') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000206', '050000000001', 'NIST CSF 2.0', 'RS.MI-01', 'RS.MI-01') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.requirements (id, framework_release_id, authority, requirement_key, title)
VALUES ('060000000207', '050000000001', 'NIST CSF 2.0', 'RS.MI-02', 'RS.MI-02') ON CONFLICT (id) DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000001', '050000000001', 'GOV-C-01', 'common', '전략 결과 검토·방향 조정', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000001', '0.1', 'Governance', '관련 ISMS-P 요구사항을 기반으로 다음 CSF 결과를 달성한다: 위험관리 전략의 결과가 검토되어 방향 조정에 활용됨.', '조직은 다음을 운영 목표로 정한다: 전략 결과 검토·방향 조정. 이를 위해 1.4.2 관리체계 점검, 1.1.1 경영진의 참여에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 GV.OV-01 결과가 지속적으로 달성되도록 관리해야 한다.
 최고경영자(CEO)와 경영진은 위험관리 성과 검토에 따른 경영 방향 조정에 대한 검토·승인 및 최종 책임을 맡는다. CISO는 관련 안건의 수립·검토·보고와 승인사항의 운영·이행을 총괄한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 관리체계가 내부 정책 및 법적 요구사항에 따라 효과적으로 운영되고 있는지 독립성과 전문성이 확보된 인력을 구성하여 연 1회 이상 점검하고, 발견된 문제점을 경영진에게 보고하여야 한다. / 최고경영자는 정보보호 및 개인정보보호 관리체계의 수립과 운영활동 전반에 경영진의 참여가 이루어질 수 있도록 보고 및 의사결정 체계를 수립하여 운영하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.
 책임 구분: CISO가 안건과 위험·영향을 검토하여 보고하고, 최고경영자(CEO)와 경영진이 주요 사항을 승인한다. 승인 결과와 이행 현황을 기록·추적한다.', '1) 법적 요구사항 및 수립된 정책에 따라 정보보호 및 개인정보보호 관리체계가 효과적으로 운영되는지를 점검하기 위한 관리체계 점검기준, 범위, 주기, 점검인력 자격요건 등을 포함한 관리체계 점검 계획을 수립하고 있는가?
  2) 관리체계 점검 계획에 따라 독립성, 객관성 및 전문성이 확보된 인력을 구성하여 연 1회 이상 점검을 수행하고 발견된 문제점을 경영진에게 보고하고 있는가?
  3) 정보보호 및 개인정보보호 관리체계의 수립 및 운영활동 전반에 경영진의 참여가 이루어질 수 있도록 보고 및 의사결정 등의 책임과 역할을 문서화하고 있는가?
  4) 전략 결과 검토·방향 조정의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 최종 승인·책임과 CISO의 수립·검토·보고·운영 역할이 구분되고 실제 이행되는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. ISMS-P 1.4.2, 1.1.1 관련 정책·설정·운영기록의 최신본과 표본.
 최고경영자(CEO)·경영진 승인 기록, CISO 검토·보고 자료, 역할·책임 구분 문서 및 승인사항 이행 기록.', ARRAY['1.4.2', '1.1.1']::text[], ARRAY['GV.OV-01']::text[], NULL, NULL, 'bf1c19738922ca263600b091e42adab9cf270c98b84574b4b06598da2a7aa556') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000015', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000001' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000001', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000001' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000118', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000001' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000002', '050000000001', 'GOV-C-02', 'common', '조직 맥락 기반 사이버보안 정책 수립·시행', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000002', '0.1', 'Governance', '관련 ISMS-P 요구사항을 기반으로 다음 CSF 결과를 달성한다: 조직 사이버보안 정책이 수립·전달·시행됨.', '조직은 다음을 운영 목표로 정한다: 조직 맥락 기반 사이버보안 정책 수립·시행. 이를 위해 1.1.5 정책 수립, 2.1.1 정책의 유지관리에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 GV.PO-01 결과가 지속적으로 달성되도록 관리해야 한다.
 최고경영자(CEO)와 경영진은 정보보호 정책과 전략적 방향에 대한 검토·승인 및 최종 책임을 맡는다. CISO는 관련 안건의 수립·검토·보고와 승인사항의 운영·이행을 총괄한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보보호와 개인정보보호 정책 및 시행문서를 수립·작성하며, 이때 조직의 정보보호와 개인정보보호 방침 및 방향을 명확하게 제시하여야 한다. 또한 정책과 시행문서는 경영진의 승인을 받고, 임직원 및 관련자에게 이해하기 쉬운 형태로 전달하여야 한다. / 정보보호 및 개인정보보호 관련 정책과 시행문서는 법령 및 규제, 상위 조직 및 관련 기관 정책과의 연계성, 조직의 대내외 환경변화 등에 따라 주기적으로 검토하여 필요한 경우 제·개정하고 그 내역을 이력관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.
 책임 구분: CISO가 안건과 위험·영향을 검토하여 보고하고, 최고경영자(CEO)와 경영진이 주요 사항을 승인한다. 승인 결과와 이행 현황을 기록·추적한다.', '1) 조직이 수행하는 모든 정보보호 및 개인정보보호 활동의 근거를 포함하는 최상위 수준의 정보보호 및 개인정보보호 정책을 수립하고 있는가?
  2) 정보보호 및 개인정보보호 정책의 시행을 위하여 필요한 세부적인 방법, 절차, 주기 등을 규정한 지침, 절차, 매뉴얼 등을 수립하고 있는가?
  3) 정보보호 및 개인정보보호 정책·시행문서의 제·개정 시 최고경영자 또는 최고경영자로부터 권한을 위임받은 자의 승인을 받고 있는가?
  4) 조직 맥락 기반 사이버보안 정책 수립·시행의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 최종 승인·책임과 CISO의 수립·검토·보고·운영 역할이 구분되고 실제 이행되는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. ISMS-P 1.1.5, 2.1.1 관련 정책·설정·운영기록의 최신본과 표본.
 최고경영자(CEO)·경영진 승인 기록, CISO 검토·보고 자료, 역할·책임 구분 문서 및 승인사항 이행 기록.', ARRAY['1.1.5', '2.1.1']::text[], ARRAY['GV.PO-01']::text[], NULL, NULL, 'a4afa1c48137376f020d1f05591546415caf751f095dc2c0c02956b7f9855dbb') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000005', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000002' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000017', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000002' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000121', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000002' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000003', '050000000001', 'GOV-C-03', 'common', '변화 반영 정책 검토·갱신·시행', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000003', '0.1', 'Governance', '관련 ISMS-P 요구사항을 기반으로 다음 CSF 결과를 달성한다: 정책이 검토·갱신되고 조직 변화가 반영됨.', '조직은 다음을 운영 목표로 정한다: 변화 반영 정책 검토·갱신·시행. 이를 위해 2.1.1 정책의 유지관리에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 GV.PO-02 결과가 지속적으로 달성되도록 관리해야 한다.
 최고경영자(CEO)와 경영진은 정보보호 정책의 제·개정 사항에 대한 검토·승인 및 최종 책임을 맡는다. CISO는 관련 안건의 수립·검토·보고와 승인사항의 운영·이행을 총괄한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보보호 및 개인정보보호 관련 정책과 시행문서는 법령 및 규제, 상위 조직 및 관련 기관 정책과의 연계성, 조직의 대내외 환경변화 등에 따라 주기적으로 검토하여 필요한 경우 제·개정하고 그 내역을 이력관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.
 책임 구분: CISO가 안건과 위험·영향을 검토하여 보고하고, 최고경영자(CEO)와 경영진이 주요 사항을 승인한다. 승인 결과와 이행 현황을 기록·추적한다.', '1) 정보보호 및 개인정보보호 관련 정책 및 시행문서에 대한 정기적인 타당성 검토 절차를 수립·이행하고 있는가?
  2) 조직의 대내외 환경에 중대한 변화 발생 시 정보보호 및 개인정보보호 관련 정책 및 시행문서에 미치는 영향을 검토하고 필요시 제·개정하고 있는가?
  3) 정보보호 및 개인정보보호 관련 정책 및 시행문서의 제·개정 시 이해 관계자의 검토를 받고 있는가?
  4) 변화 반영 정책 검토·갱신·시행의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 최종 승인·책임과 CISO의 수립·검토·보고·운영 역할이 구분되고 실제 이행되는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. ISMS-P 2.1.1 관련 정책·설정·운영기록의 최신본과 표본.
 최고경영자(CEO)·경영진 승인 기록, CISO 검토·보고 자료, 역할·책임 구분 문서 및 승인사항 이행 기록.', ARRAY['2.1.1']::text[], ARRAY['GV.PO-02']::text[], NULL, NULL, '3c4face07de18c32a4942d509d5ca3ad6cf257c800dec8c733d7b17f0d28c4e4') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000017', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000003' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000122', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000003' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000004', '050000000001', 'GOV-C-04', 'common', '위험관리 목표 수립·합의', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000004', '0.1', 'Governance', '사이버보안 위험관리 목표가 수립되고 경영진 및 주요 이해관계자와 합의된다.', '조직은 다음을 운영 목표로 정한다: 위험관리 목표 수립·합의. 이를 위해 1.2.3 위험 평가, 1.1.1 경영진의 참여에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 GV.RM-01 결과가 지속적으로 달성되도록 관리해야 한다.
 최고경영자(CEO)와 경영진은 위험관리 목표와 주요 변경사항에 대한 검토·승인 및 최종 책임을 맡는다. CISO는 관련 안건의 수립·검토·보고와 승인사항의 운영·이행을 총괄한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 조직의 대내외 환경분석을 통하여 유형별 위협정보를 수집하고 조직에 적합한 위험 평가 방법을 선정하여 관리체계 전 영역에 대하여 연 1회 이상 위험을 평가하며, 수용할 수 있는 위험은 경영진의 승인을 받아 관리하여야 한다. / 최고경영자는 정보보호 및 개인정보보호 관리체계의 수립과 운영활동 전반에 경영진의 참여가 이루어질 수 있도록 보고 및 의사결정 체계를 수립하여 운영하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.
 책임 구분: CISO가 안건과 위험·영향을 검토하여 보고하고, 최고경영자(CEO)와 경영진이 주요 사항을 승인한다. 승인 결과와 이행 현황을 기록·추적한다.', '1) 조직 또는 서비스의 특성에 따라 다양한 측면에서 발생할 수 있는 위험을 식별하고 평가할 수 있는 방법을 정의하고 있는가?
  2) 위험관리 방법 및 절차(수행인력, 기간, 대상, 방법, 예산 등)를 구체화한 위험관리계획을 매년 수립하고 있는가?
  3) 위험관리계획에 따라 연 1회 이상 정기적으로 또는 필요한 시점에 위험평가를 수행하고 있는가?
  4) 위험관리 목표 수립·합의의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
  5) 위험관리 목표의 승인 주체와 주요 이해관계자가 식별되고 합의·변경 이력이 관리되는가?
 추가 확인) 최고경영자(CEO)·경영진의 최종 승인·책임과 CISO의 수립·검토·보고·운영 역할이 구분되고 실제 이행되는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. ISMS-P 1.2.3, 1.1.1 관련 정책·설정·운영기록의 최신본과 표본.
 최고경영자(CEO)·경영진 승인 기록, CISO 검토·보고 자료, 역할·책임 구분 문서 및 승인사항 이행 기록.', ARRAY['1.2.3', '1.1.1']::text[], ARRAY['GV.RM-01']::text[], NULL, NULL, '243d34112976284615d9b7d7a90b566fd87e4e7223719d8d35f98a854259d7d6') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000009', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000004' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000001', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000004' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000123', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000004' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000005', '050000000001', 'GOV-C-05', 'common', '위험선호도·위험허용치 관리', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000005', '0.1', 'Governance', '위험선호도와 위험허용치가 승인권자에 의해 문서화되고 정기적으로 재검토된다.', '조직은 다음을 운영 목표로 정한다: 위험선호도·위험허용치 관리. 이를 위해 1.2.3 위험 평가에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 GV.RM-02 결과가 지속적으로 달성되도록 관리해야 한다. 위험선호도·허용치의 승인 주체와 정기 재검토 주기를 정하고 변경·합의 이력을 문서화한다.
 최고경영자(CEO)와 경영진은 위험선호도·위험허용치와 주요 변경사항에 대한 검토·승인 및 최종 책임을 맡는다. CISO는 관련 안건의 수립·검토·보고와 승인사항의 운영·이행을 총괄한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 조직의 대내외 환경분석을 통하여 유형별 위협정보를 수집하고 조직에 적합한 위험 평가 방법을 선정하여 관리체계 전 영역에 대하여 연 1회 이상 위험을 평가하며, 수용할 수 있는 위험은 경영진의 승인을 받아 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.
 책임 구분: CISO가 안건과 위험·영향을 검토하여 보고하고, 최고경영자(CEO)와 경영진이 주요 사항을 승인한다. 승인 결과와 이행 현황을 기록·추적한다.', '1) 조직 또는 서비스의 특성에 따라 다양한 측면에서 발생할 수 있는 위험을 식별하고 평가할 수 있는 방법을 정의하고 있는가?
  2) 위험관리 방법 및 절차(수행인력, 기간, 대상, 방법, 예산 등)를 구체화한 위험관리계획을 매년 수립하고 있는가?
  3) 위험관리계획에 따라 연 1회 이상 정기적으로 또는 필요한 시점에 위험평가를 수행하고 있는가?
  4) 위험선호도·위험허용치 관리의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
  5) 현업 부서를 포함한 주요 이해관계자가 위험선호도·허용치의 수립과 변경에 합의했는가?
 추가 확인) 최고경영자(CEO)·경영진의 최종 승인·책임과 CISO의 수립·검토·보고·운영 역할이 구분되고 실제 이행되는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. ISMS-P 1.2.3 관련 정책·설정·운영기록의 최신본과 표본.
 최고경영자(CEO)·경영진 승인 기록, CISO 검토·보고 자료, 역할·책임 구분 문서 및 승인사항 이행 기록.', ARRAY['1.2.3']::text[], ARRAY['GV.RM-02']::text[], NULL, NULL, '1761c1e9e98a7c408b9d38fdc752c29601c7e8a7d457376feb0e8920055ff111') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000009', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000005' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000124', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000005' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000006', '050000000001', 'GOV-C-06', 'common', '위험 대응 방향 수립·전달', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000006', '0.1', 'Governance', '관련 ISMS-P 요구사항을 기반으로 다음 CSF 결과를 달성한다: 위험 대응 방향(수용·회피·전가·감소 등)이 수립·전달됨.', '조직은 다음을 운영 목표로 정한다: 위험 대응 방향 수립·전달. 식별·평가된 위험에 대해 수용·회피·전가·감소 등 적절한 대응방식을 선택하고 책임자·승인기준·이행계획을 정해 관련자에게 전달한다. 이를 위해 1.2.4 보호대책 선정에 관한 정책·절차·기술적 조치를 수립·이행해야 한다.
 최고경영자(CEO)와 경영진은 전략적 위험 대응 방향과 보호대책 이행계획에 대한 검토·승인 및 최종 책임을 맡는다. CISO는 관련 안건의 수립·검토·보고와 승인사항의 운영·이행을 총괄한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 위험 평가 결과에 따라 식별된 위험을 처리하기 위하여 조직에 적합한 보호대책을 선정하고, 보호대책의 우선순위와 일정·담당자·예산 등을 포함한 이행계획을 수립하여 경영진의 승인을 받아야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.
 책임 구분: CISO가 안건과 위험·영향을 검토하여 보고하고, 최고경영자(CEO)와 경영진이 주요 사항을 승인한다. 승인 결과와 이행 현황을 기록·추적한다.', '1) 식별된 위험에 대한 처리 전략(감소, 회피, 전가, 수용 등)을 수립하고 위험처리를 위한 보호대책을 선정하고 있는가?
  2) 보호대책의 우선순위를 고려하여 일정, 담당부서 및 담당자, 예산 등의 항목을 포함한 보호대책 이행계획을 수립하고 경영진에 보고하고 있는가?
  3) 위험 대응 방향 수립·전달의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 최종 승인·책임과 CISO의 수립·검토·보고·운영 역할이 구분되고 실제 이행되는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. ISMS-P 1.2.4 관련 정책·설정·운영기록의 최신본과 표본.
 최고경영자(CEO)·경영진 승인 기록, CISO 검토·보고 자료, 역할·책임 구분 문서 및 승인사항 이행 기록.', ARRAY['1.2.4']::text[], ARRAY['GV.RM-04']::text[], NULL, NULL, 'beb1ef6c9d32c6bfa3784f110d170d8b7599485db296b044245a5a8b19da6b0b') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000010', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000006' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000126', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000006' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000007', '050000000001', 'GOV-C-07', 'common', '내·외부 위험정보 보고·공유체계 수립', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000007', '0.1', 'Governance', '내·외부 사이버보안 위험정보가 정해진 보고·공유체계를 통해 필요한 이해관계자에게 전달된다.', '조직은 다음을 운영 목표로 정한다: 내·외부 위험 정보 소통체계 수립. 이를 위해 1.1.3 조직 구성, 1.3.2 보호대책 공유, 2.3.2 외부자 계약 시 보안에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 GV.RM-05 결과가 지속적으로 달성되도록 관리해야 한다. 공급자와 제3자에서 발생한 위험정보도 수집·평가하여 관련 부서와 공유한다.
 최고경영자(CEO)와 경영진은 내·외부 위험정보 보고·공유체계 수립에 관한 기본방침과 주요 의사결정에 대한 검토·승인 및 최종 책임을 맡는다. CISO는 관련 안건의 수립·검토·보고와 승인사항의 운영·이행을 총괄한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 최고경영자는 정보보호와 개인정보보호의 효과적 구현을 위한 실무조직, 조직 전반의 정보보호와 개인정보보호 관련 주요 사항을 검토 및 의결할 수 있는 위원회, 전사적 보호활동을 위한 부서별 정보보호와 개인정보보호 담당자로 구성된 협의체를 구성하여 운영하여야 한다. / 보호대책의 실제 운영 또는 시행할 부서 및 담당자를 파악하여 관련 내용을 공유하고 교육하여 지속적으로 운영되도록 하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.
 책임 구분: CISO가 안건과 위험·영향을 검토하여 보고하고, 최고경영자(CEO)와 경영진이 주요 사항을 승인한다. 승인 결과와 이행 현황을 기록·추적한다.', '1) 정보보호 최고책임자 및 개인정보 보호책임자의 업무를 지원하고 조직의 정보보호 및 개인정보보호 활동을 체계적으로 이행하기 위하여 전문성을 갖춘 실무조직을 구성하여 운영하고 있는가?
  2) 조직 전반에 걸친 중요한 정보보호 및 개인정보보호 관련사항에 대하여 검토, 승인 및 의사결정을 할 수 있는 위원회를 구성하여 운영하고 있는가?
  3) 전사적 정보보호 및 개인정보보호 활동을 위하여 정보보호 및 개인정보보호 관련 담당자 및 부서별 담당자로 구성된 실무 협의체를 구성하여 운영하고 있는가?
  4) 내·외부 위험 정보 소통체계 수립의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 최종 승인·책임과 CISO의 수립·검토·보고·운영 역할이 구분되고 실제 이행되는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. ISMS-P 1.1.3, 1.3.2, 2.3.2 관련 정책·설정·운영기록의 최신본과 표본.
 최고경영자(CEO)·경영진 승인 기록, CISO 검토·보고 자료, 역할·책임 구분 문서 및 승인사항 이행 기록.', ARRAY['1.1.3', '1.3.2', '2.3.2']::text[], ARRAY['GV.RM-05']::text[], NULL, NULL, 'd88def9231c22111a4f1568d9e2e33203165bf3c9ad518ee6196eba2e0a18f1c') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000003', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000007' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000012', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000007' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000043', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000007' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000127', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000007' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000008', '050000000001', 'GOV-C-08', 'common', '위험 산정·기록·분류·우선순위 표준화', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000008', '0.1', 'Governance', '관련 ISMS-P 요구사항을 기반으로 다음 CSF 결과를 달성한다: 위험 산정·문서화·분류·우선순위화의 표준 방법이 수립됨.', '조직은 다음을 운영 목표로 정한다: 위험 산정·기록·분류·우선순위 표준화. 이를 위해 1.2.3 위험 평가에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 GV.RM-06 결과가 지속적으로 달성되도록 관리해야 한다.
 최고경영자(CEO)와 경영진은 위험 산정·기록·분류·우선순위 표준화에 관한 기본방침과 주요 의사결정에 대한 검토·승인 및 최종 책임을 맡는다. CISO는 관련 안건의 수립·검토·보고와 승인사항의 운영·이행을 총괄한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 조직의 대내외 환경분석을 통하여 유형별 위협정보를 수집하고 조직에 적합한 위험 평가 방법을 선정하여 관리체계 전 영역에 대하여 연 1회 이상 위험을 평가하며, 수용할 수 있는 위험은 경영진의 승인을 받아 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.
 책임 구분: CISO가 안건과 위험·영향을 검토하여 보고하고, 최고경영자(CEO)와 경영진이 주요 사항을 승인한다. 승인 결과와 이행 현황을 기록·추적한다.', '1) 조직 또는 서비스의 특성에 따라 다양한 측면에서 발생할 수 있는 위험을 식별하고 평가할 수 있는 방법을 정의하고 있는가?
  2) 위험관리 방법 및 절차(수행인력, 기간, 대상, 방법, 예산 등)를 구체화한 위험관리계획을 매년 수립하고 있는가?
  3) 위험관리계획에 따라 연 1회 이상 정기적으로 또는 필요한 시점에 위험평가를 수행하고 있는가?
  4) 위험 산정·기록·분류·우선순위 표준화의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 최종 승인·책임과 CISO의 수립·검토·보고·운영 역할이 구분되고 실제 이행되는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. ISMS-P 1.2.3 관련 정책·설정·운영기록의 최신본과 표본.
 최고경영자(CEO)·경영진 승인 기록, CISO 검토·보고 자료, 역할·책임 구분 문서 및 승인사항 이행 기록.', ARRAY['1.2.3']::text[], ARRAY['GV.RM-06']::text[], NULL, NULL, '8a9cef76858f3d621cca02e2a983f679891a6ae6f1da4fce97016b46617e0789') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000009', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000008' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000128', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000008' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000009', '050000000001', 'GOV-C-09', 'common', '경영진 책임성과 위험 인식 문화 조성', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000009', '0.1', 'Governance', '관련 ISMS-P 요구사항을 기반으로 다음 CSF 결과를 달성한다: 경영진이 사이버보안 위험에 대한 책임을 지고 위험 문화를 조성함.', '최고경영자(CEO)와 경영진은 사이버보안 위험에 대한 최종 책임과 의무를 지며, 위험을 인식하고 윤리적이며 지속적으로 개선하는 조직문화를 조성해야 한다. 이사회가 있는 경우 조직의 지배구조와 권한에 따라 감독·의결 역할을 명확히 한다. CISO는 보안전략 수립 지원, 위험 검토·보고 및 보안 운영을 총괄한다. 이를 위해 ISMS-P 1.1.1, 1.1.2, 2.2.4에 관한 정책·절차와 인식제고·교육훈련을 운영하고 효과성을 평가한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서
 이사회(설치 및 권한에 따라 해당 시)', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 3) 최고경영자는 관리체계의 수립·운영에 경영진이 참여하는 보고·의사결정 체계를 운영하고, 임원급 최고책임자를 지정한다. 4) 연간 인식제고 및 교육훈련 계획을 수립·운영하고 효과성을 평가해 위험 인식 문화 개선에 반영한다. 5) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.
 책임 구분: CISO가 안건과 위험·영향을 검토하여 보고하고, 최고경영자(CEO)와 경영진이 주요 사항을 승인한다. 승인 결과와 이행 현황을 기록·추적한다.
 이사회가 있는 경우 감독·의결 범위와 경영진·CISO 간 보고체계를 문서화한다.', '1) 경영진의 정보보호·개인정보보호 책임과 의사결정 역할이 문서화되어 있는가?
  2) 경영진이 정보보호·개인정보보호 활동을 정기적으로 보고받고 검토·승인하는가?
  3) 최고경영자가 임원급 정보보호 및 개인정보보호 최고책임자를 공식 지정했는가?
  4) 임직원과 관련 외부자를 대상으로 인식제고·교육훈련을 운영하고 효과성을 평가해 위험 인식 문화 개선에 반영하는가?
  5) 경영진 책임성과 위험 인식 문화 조성의 달성 여부를 정책·운영기록과 표본으로 입증할 수 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 최종 승인·책임과 CISO의 수립·검토·보고·운영 역할이 구분되고 실제 이행되는가?
 추가 확인) 이사회가 있는 경우 감독·의결 역할과 보고체계가 정의되어 있는가?', '정보보호 전략·정책, 경영진 보고·승인 기록, 위원회 회의록, 최고책임자 지정 문서, 인식제고·교육훈련 계획과 결과, 효과성 평가 및 개선계획. ISMS-P 1.1.1, 1.1.2, 2.2.4 관련 최신 기록과 표본.
 최고경영자(CEO)·경영진 승인 기록, CISO 검토·보고 자료, 역할·책임 구분 문서 및 승인사항 이행 기록.', ARRAY['1.1.1', '1.1.2', '2.2.4']::text[], ARRAY['GV.RR-01']::text[], NULL, NULL, '366f01f0d83dfd90b8ef5ff6f1f0ce88967816ec2e507203d195e78e2161d684') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000001', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000009' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000002', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000009' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000039', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000009' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000130', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000009' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000010', '050000000001', 'GOV-C-10', 'common', '위험관리 역할·책임·권한 관리', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000010', '0.1', 'Governance', '사이버보안 위험관리의 역할·책임·권한이 통제 책임 주체와 협업 부서별로 정의·전달·관리된다.', '조직은 다음을 운영 목표로 정한다: 위험관리 역할·책임·권한 관리. 이를 위해 1.1.3 조직 구성, 2.1.2 조직의 유지관리, 1.1.2 최고책임자의 지정에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 GV.RR-02 결과가 지속적으로 달성되도록 관리해야 한다.
 최고경영자(CEO)와 경영진은 주요 역할·책임·권한 체계 및 최고책임자 지정을 승인한다. CISO와 각 통제 책임부서장은 승인된 체계의 운영·유지관리를 담당한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '정보보호 최고책임자(CISO) / 각 통제 책임부서장', '최고경영자(CEO) / 경영진, 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 최고경영자는 정보보호와 개인정보보호의 효과적 구현을 위한 실무조직, 조직 전반의 정보보호와 개인정보보호 관련 주요 사항을 검토 및 의결할 수 있는 위원회, 전사적 보호활동을 위한 부서별 정보보호와 개인정보보호 담당자로 구성된 협의체를 구성하여 운영하여야 한다. / 조직의 각 구성원에게 정보보호와 개인정보보호 관련 역할 및 책임을 할당하고, 그 활동을 평가할 수 있는 체계와 조직 및 조직의 구성원 간 상호 의사소통할 수 있는 체계를 수립하여 운영하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.
 최고경영자(CEO)·경영진의 승인 역할과 CISO·통제 책임부서장의 운영 역할을 책임분장표에 구분한다.', '1) 정보보호 최고책임자 및 개인정보 보호책임자의 업무를 지원하고 조직의 정보보호 및 개인정보보호 활동을 체계적으로 이행하기 위하여 전문성을 갖춘 실무조직을 구성하여 운영하고 있는가?
  2) 조직 전반에 걸친 중요한 정보보호 및 개인정보보호 관련사항에 대하여 검토, 승인 및 의사결정을 할 수 있는 위원회를 구성하여 운영하고 있는가?
  3) 전사적 정보보호 및 개인정보보호 활동을 위하여 정보보호 및 개인정보보호 관련 담당자 및 부서별 담당자로 구성된 실무 협의체를 구성하여 운영하고 있는가?
  4) 위험관리 역할·책임·권한 관리의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
 추가 확인) 주요 역할·책임·권한과 최고책임자 지정이 최고경영자(CEO)·경영진의 승인을 받았는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. ISMS-P 1.1.3, 2.1.2, 1.1.2 관련 정책·설정·운영기록의 최신본과 표본.
 최고경영자(CEO)·경영진 승인 책임분장표 및 최고책임자 지정 기록.', ARRAY['1.1.3', '2.1.2', '1.1.2']::text[], ARRAY['GV.RR-02']::text[], NULL, NULL, '0a6cea8703732cdbaf47b3c9df75fbb5beabf3fd5c2a7b45608f0ee32fe9583d') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000003', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000010' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000018', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000010' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000002', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000010' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000131', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000010' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000011', '050000000001', 'GOV-C-11', 'common', '위험 전략에 상응하는 자원 할당', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000011', '0.1', 'Governance', '관련 ISMS-P 요구사항을 기반으로 다음 CSF 결과를 달성한다: 적정한 자원이 사이버보안 위험 전략에 상응해 할당됨.', '최고경영자와 경영진은 사이버보안 위험전략에 필요한 예산·인력·기술 자원을 최종 승인하고 할당해야 한다. 정보보호 최고책임자(CISO)는 필요한 자원을 검토·요청하고 승인된 자원의 배분·사용 현황과 운영성과를 관리한다. 이를 위해 1.1.6 자원 할당에 관한 정책·절차와 기록을 수립·이행한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 개인정보보호책임자(CPO), 전사 위험관리, 기획·전략, 재무, 인사, IT 운영, 각 업무부서', '1) 위험전략과 현재 위험수준을 바탕으로 필요한 예산·인력·기술 자원을 산정한다. 2) CISO는 자원 소요를 검토·요청하고 운영계획을 수립한다. 3) 최고경영자와 경영진은 자원 할당을 최종 승인하며, 배분 결과와 운영성과를 정기 검토한다. 4) 1.1.6의 전문인력 확보 및 관리체계 운영자원 요구를 반영하고 미흡사항을 개선계획에 등록한다.', '1) 정보보호 및 개인정보보호 분야별 전문인력을 확보하고 있는가?
  2) CISO가 위험전략과 현재 위험수준을 근거로 필요한 예산·인력·기술 자원을 검토하고 경영진에 요청하는가?
  3) 최고경영자 또는 경영진이 자원 할당을 최종 승인하고 승인 근거를 기록하는가?
  4) 승인된 자원이 위험전략에 맞게 배분·사용되는지 운영성과와 함께 정기 검토하는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. ISMS-P 1.1.6 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['1.1.6']::text[], ARRAY['GV.RR-03']::text[], NULL, NULL, 'f4abbce281dfdc781f2c9068e5910686b8197aafab4939128e15b5a321c47920') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000006', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000011' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000132', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000011' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000012', '050000000001', 'GOV-E-01', 'enhancement', '조직 미션-위험관리 방향 연계', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000012', '0.1', 'Governance', 'ISMS-P의 잔여 미충족 범위를 보완하여 다음 CSF 결과를 달성한다: 조직의 미션이 이해되고 사이버보안 위험관리의 방향을 제시함.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: 조직 미션-위험관리 방향 연계. 미션을 위험관리 전략·우선순위에 반영하는 연계 절차를 정의한다.
 최고경영자(CEO)와 경영진은 조직 미션-위험관리 방향 연계에 관한 기본방침과 주요 의사결정에 대한 검토·승인 및 최종 책임을 맡는다. CISO는 관련 안건의 수립·검토·보고와 승인사항의 운영·이행을 총괄한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 미션을 위험관리 전략·우선순위에 반영하는 연계 절차를 정의한다. 3) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.
 책임 구분: CISO가 안건과 위험·영향을 검토하여 보고하고, 최고경영자(CEO)와 경영진이 주요 사항을 승인한다. 승인 결과와 이행 현황을 기록·추적한다.', '1) 조직 미션-위험관리 방향 연계 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(미션을 위험관리 전략·우선순위에 반영하는 연계 절차를 정의한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 최종 승인·책임과 CISO의 수립·검토·보고·운영 역할이 구분되고 실제 이행되는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.
 최고경영자(CEO)·경영진 승인 기록, CISO 검토·보고 자료, 역할·책임 구분 문서 및 승인사항 이행 기록.', ARRAY['1.1.4', '1.1.1', '1.2.3']::text[], ARRAY['GV.OC-01']::text[], 'ISMS-P는 조직 미션을 사이버보안 위험관리 전략과 우선순위에 직접 연결하도록 명시적으로 요구하지 않는다.', 'GV.OC-01 - 조직의 미션이 이해되고 사이버보안 위험관리의 방향을 제시함', 'f034532559e27bd0e7a708a28566015d5978a99d13ba6e1f61e016693dc10851') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000004', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000012' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000001', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000012' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000009', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000012' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000113', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000012' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000013', '050000000001', 'GOV-E-02', 'enhancement', '이해관계자 식별 및 요구사항 반영', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000013', '0.1', 'Governance', '내·외부 이해관계자가 식별되고 사이버보안 관련 요구사항과 기대가 위험관리 의사결정에 반영된다.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: 이해관계자 요구/식별 반영. 이해관계자 목록, 요구사항 수집·평가, 책임자, 반영 여부 승인 및 정기 검토 절차를 운영한다.
 최고경영자(CEO)와 경영진은 이해관계자 식별 및 요구사항 반영에 관한 기본방침과 주요 의사결정에 대한 검토·승인 및 최종 책임을 맡는다. CISO는 관련 안건의 수립·검토·보고와 승인사항의 운영·이행을 총괄한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 이해관계자 목록, 요구사항 수집·평가, 책임자, 반영 여부 승인 및 정기 검토 절차를 운영한다. 3) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.
 책임 구분: CISO가 안건과 위험·영향을 검토하여 보고하고, 최고경영자(CEO)와 경영진이 주요 사항을 승인한다. 승인 결과와 이행 현황을 기록·추적한다.', '1) 이해관계자 요구/식별 반영 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(이해관계자 목록, 요구사항 수집·평가, 책임자, 반영 여부 승인 및 정기 검토 절차를 운영한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 최종 승인·책임과 CISO의 수립·검토·보고·운영 역할이 구분되고 실제 이행되는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.
 최고경영자(CEO)·경영진 승인 기록, CISO 검토·보고 자료, 역할·책임 구분 문서 및 승인사항 이행 기록.', ARRAY['1.1.5', '1.4.1']::text[], ARRAY['GV.OC-02']::text[], 'ISMS-P는 이해관계자의 식별·요구사항 파악을 일부 다루지만, 이를 사이버보안 위험관리 의사결정에 체계적으로 반영하는 절차를 명시하지 않는다.', 'GV.OC-02 - 내·외부 이해관계자와 그들의 기대·요구가 파악·반영됨', '4808a905a4bef7bb8ca7be41bbc08de634f496d45dd7f4e8d4f8a1affef06eb4') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000005', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000013' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000014', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000013' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000114', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000013' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000014', '050000000001', 'GOV-E-03', 'enhancement', '외부 이해관계자 기대 파악·소통', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000014', '0.1', 'Governance', 'ISMS-P의 잔여 미충족 범위를 보완하여 다음 CSF 결과를 달성한다: 이해관계자가 의존하는 핵심 목표·역량·서비스가 파악·전달됨.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: 외부 이해관계자 기대 파악·소통. 외부 이해관계자 식별, 기대·의존성 수집, 중요도 평가, 승인 및 정기 소통 절차를 정의한다.
 최고경영자(CEO)와 경영진은 외부 이해관계자 기대 파악·소통에 관한 기본방침과 주요 의사결정에 대한 검토·승인 및 최종 책임을 맡는다. CISO는 관련 안건의 수립·검토·보고와 승인사항의 운영·이행을 총괄한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 외부 이해관계자 식별, 기대·의존성 수집, 중요도 평가, 승인 및 정기 소통 절차를 정의한다. 3) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.
 책임 구분: CISO가 안건과 위험·영향을 검토하여 보고하고, 최고경영자(CEO)와 경영진이 주요 사항을 승인한다. 승인 결과와 이행 현황을 기록·추적한다.', '1) 외부 이해관계자 기대 파악·소통 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(외부 이해관계자 식별, 기대·의존성 수집, 중요도 평가, 승인 및 정기 소통 절차를 정의한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 최종 승인·책임과 CISO의 수립·검토·보고·운영 역할이 구분되고 실제 이행되는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.
 최고경영자(CEO)·경영진 승인 기록, CISO 검토·보고 자료, 역할·책임 구분 문서 및 승인사항 이행 기록.', ARRAY['1.2.2', '1.1.4', '2.12.1']::text[], ARRAY['GV.OC-04']::text[], 'ISMS-P 2.12.1은 재해·재난 대응체계를 다루지만, 외부 이해관계자가 의존하는 핵심 목표·역량·서비스와 복구 관련 정보를 식별하여 정기적으로 전달하는 절차는 구체적으로 요구하지 않는다.', 'GV.OC-04 - 이해관계자가 의존하는 핵심 목표·역량·서비스가 파악·전달됨', '0262096bde36d72ce80589fef931c0d5e35cabbabc1ef74fbb43f3d6a9713a98') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000008', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000014' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000004', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000014' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000034', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000014' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000116', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000014' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000015', '050000000001', 'GOV-E-04', 'enhancement', '위험 전략 검토 및 조정', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000015', '0.1', 'Governance', 'ISMS-P의 잔여 미충족 범위를 보완하여 다음 CSF 결과를 달성한다: 조직·기술·법령 변화 또는 성과 검토 결과에 따라 위험관리 전략 자체가 검토·조정됨.', '조직은 위험관리 전략 자체의 적정성을 정기적으로 검토하고, 중대한 조직·기술·법령 변화나 성과 검토 결과가 발생하면 전략의 목표·우선순위·자원배분·위험 대응 방향을 조정해야 한다. 변경사항, 승인 및 이행 결과는 기록·추적한다.
 최고경영자(CEO)와 경영진은 위험관리 전략의 검토·조정 사항에 대한 검토·승인 및 최종 책임을 맡는다. CISO는 관련 안건의 수립·검토·보고와 승인사항의 운영·이행을 총괄한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 정기적이거나 중대한 변화 발생시 전략 적정성을 검토하고 변경사항·승인·이행 결과를 기록·추적한다. 3) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.
 책임 구분: CISO가 안건과 위험·영향을 검토하여 보고하고, 최고경영자(CEO)와 경영진이 주요 사항을 승인한다. 승인 결과와 이행 현황을 기록·추적한다.', '1) 위험 전략 검토 및 조정 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(정기적이거나 중대한 변화 발생시 전략 적정성을 검토하고 변경사항·승인·이행 결과를 기록·추적한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 최종 승인·책임과 CISO의 수립·검토·보고·운영 역할이 구분되고 실제 이행되는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.
 최고경영자(CEO)·경영진 승인 기록, CISO 검토·보고 자료, 역할·책임 구분 문서 및 승인사항 이행 기록.', ARRAY['1.4.2', '1.4.3']::text[], ARRAY['GV.OV-02']::text[], 'GV.OV-01은 위험관리 활동의 결과를 검토해 경영 방향을 조정하는 통제이다. GV.OV-02는 조직·기술·법령 변화와 성과 검토 결과에 따라 위험관리 전략 자체를 정기·수시 검토하고 조정하는 절차가 ISMS-P에 명확하지 않은 잔여 범위를 보완한다.', 'GV.OV-02 - 조직·기술·법령 변화와 성과 검토 결과에 따라 위험관리 전략 자체가 검토·조정됨', '661a40820c58ccad9ae3791eacd65bacbdbf79b2abd94474e26d611dbfc90828') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000015', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000015' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000016', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000015' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000119', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000015' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000016', '050000000001', 'GOV-E-05', 'enhancement', '사이버보안 위험관리 활동·결과의 ERM 통합', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000016', '0.1', 'Governance', 'ISMS-P의 잔여 미충족 범위를 보완하여 다음 CSF 결과를 달성한다: 사이버보안 위험관리가 전사 위험관리(ERM)에 통합됨.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: 사이버보안위험관리 활동,결과의 ERM 통합. 사이버보안 위험을 전사 위험등록부에 포함하고 재무·운영·법규·평판 위험과 연계해 평가·수용·경영진 보고·개선조치를 동일한 ERM 주기로 관리한다.
 최고경영자(CEO)와 경영진은 사이버보안 위험관리 활동·결과의 ERM 통합에 관한 기본방침과 주요 의사결정에 대한 검토·승인 및 최종 책임을 맡는다. CISO는 관련 안건의 수립·검토·보고와 승인사항의 운영·이행을 총괄한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 사이버보안 위험을 전사 위험등록부에 포함하고 재무·운영·법규·평판 위험과 연계해 평가·수용·경영진 보고·개선조치를 동일한 ERM 주기로 관리한다. 3) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.
 책임 구분: CISO가 안건과 위험·영향을 검토하여 보고하고, 최고경영자(CEO)와 경영진이 주요 사항을 승인한다. 승인 결과와 이행 현황을 기록·추적한다.', '1) 사이버보안위험관리 활동,결과의 ERM 통합 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(사이버보안 위험을 전사 위험등록부에 포함하고 재무·운영·법규·평판 위험과 연계해 평가·수용·경영진 보고·개선조치를 동일한 ERM 주기로 관리한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 최종 승인·책임과 CISO의 수립·검토·보고·운영 역할이 구분되고 실제 이행되는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.
 최고경영자(CEO)·경영진 승인 기록, CISO 검토·보고 자료, 역할·책임 구분 문서 및 승인사항 이행 기록.', ARRAY['1.2.3']::text[], ARRAY['GV.RM-03']::text[], 'ISMS-P 1.2.3은 정보보호 위험평가와 위험수용을 요구하지만, 사이버보안 위험관리의 활동과 결과를 전사 위험관리(ERM) 프로세스에 포함·연계하도록 명시적으로 요구하지 않는다.', 'GV.RM-03 - 사이버보안 위험관리가 전사 위험관리(ERM)에 통합됨', '07c5e903d27fc07890152b7244c8bd29a804b0de1038ab131430dcf2e897c8f0') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000009', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000016' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000125', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000016' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000017', '050000000001', 'GOV-E-06', 'enhancement', '전략적 기회·긍정적 위험', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000017', '0.1', 'Governance', '대응하는 국내 인증기준이 없는 전략적 기회와 긍정적 위험을 식별·평가하고 의사결정에 활용한다.', '조직은 다음 목적을 달성하기 위한 신규통제를 수립·운영해야 한다: 전략적 기회·긍정적 위험. 위험관리 절차에 긍정적 위험·기회 식별, 가치·효과 평가, 의사결정 및 추적 항목을 추가한다.
 최고경영자(CEO)와 경영진은 전략적 기회·긍정적 위험에 관한 기본방침과 주요 의사결정에 대한 검토·승인 및 최종 책임을 맡는다. CISO는 관련 안건의 수립·검토·보고와 승인사항의 운영·이행을 총괄한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 전체, 경영진 의사결정, 위험관리 및 정보보호 관리체계에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '최고경영자(CEO) / 경영진', '정보보호 최고책임자(CISO), 전사 위험관리, 기획·전략, 법무·컴플라이언스, 내부감사, 각 업무부서', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 위험관리 절차에 긍정적 위험·기회 식별, 가치·효과 평가, 의사결정 및 추적 항목을 추가한다. 3) 경영 의사결정 체계에 보안 목표·위험·책임·보고주기를 연결하고 승인된 정책과 회의체로 운영한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.
 책임 구분: CISO가 안건과 위험·영향을 검토하여 보고하고, 최고경영자(CEO)와 경영진이 주요 사항을 승인한다. 승인 결과와 이행 현황을 기록·추적한다.', '1) 전략적 기회·긍정적 위험 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(위험관리 절차에 긍정적 위험·기회 식별, 가치·효과 평가, 의사결정 및 추적 항목을 추가한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 최종 승인·책임과 CISO의 수립·검토·보고·운영 역할이 구분되고 실제 이행되는가?', '정보보호 전략·정책, 위험등록부, 경영진 보고·승인 기록, 위원회 회의록, KPI/KRI 및 개선계획. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.
 최고경영자(CEO)·경영진 승인 기록, CISO 검토·보고 자료, 역할·책임 구분 문서 및 승인사항 이행 기록.', ARRAY[]::text[], ARRAY['GV.RM-07']::text[], '전략적 기회와 긍정적 위험을 식별하고 논의하도록 요구하는 국내 직접 기준이 확인되지 않는다.', 'GV.RM-07 - 전략적 기회(긍정적 위험)가 식별·논의됨', '825b72abff57486715a8902b399ea97cea2a4ce3f3d163958ccb1cd41a031f0f') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000129', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000017' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000018', '050000000001', 'AST-C-01', 'common', '하드웨어 자산 인벤토리 유지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000018', '0.1', 'Asset management', '하드웨어 자산 인벤토리가 자산 소유자·위치·상태·변경·폐기 이력을 포함해 최신 상태로 유지된다.', '조직은 다음을 운영 목표로 정한다: 하드웨어 자산 인벤토리 유지. 이를 위해 1.2.1 정보자산 식별, 2.1.3 정보자산 관리에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 ID.AM-01 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 정보·데이터·하드웨어·소프트웨어·서비스 및 관련 흐름에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '정보자산 관리책임자 / IT 운영부서', '업무부서 자산소유자, 정보보호, 구매·계약, 개발·운영, 개인정보보호', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 자산과 데이터 흐름을 식별해 소유자·중요도·상태·수명주기를 기록하고 변경 시 최신성을 검증한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 조직의 업무특성에 따라 정보자산 분류기준을 수립하여 관리체계 범위 내 모든 정보자산을 식별·분류하고, 중요도를 산정한 후 그 목록을 최신으로 관리하여야 한다. / 정보자산의 용도와 중요도에 따른 취급 절차 및 보호대책을 수립·이행하고, 자산별 책임소재를 명확히 정의하여 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보자산의 분류기준을 수립하고 정보보호 및 개인정보보호 관리체계 범위 내의 모든 자산을 식별하여 목록으로 관리하고 있는가?
  2) 식별된 정보자산에 대하여 법적 요구사항 및 업무에 미치는 영향 등을 고려하여 중요도를 결정하고 보안등급을 부여하고 있는가?
  3) 정기적으로 정보자산 현황을 조사하여 정보자산목록을 최신으로 유지하고 있는가?
  4) 하드웨어 자산 인벤토리 유지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '정보자산·데이터 목록, 자산소유자 지정표, 구성도·데이터 흐름도, 변경·반출·폐기 기록, 정기 검토 결과. ISMS-P 1.2.1, 2.1.3 관련 정책·설정·운영기록의 최신본과 표본. 자산 소유자·위치·상태·변경·폐기 이력과 정기 검토 기록.', ARRAY['1.2.1', '2.1.3']::text[], ARRAY['ID.AM-01']::text[], NULL, NULL, 'b25741c52e099f5f809f4cae664c08eb197d12746b876de9ccac061bc870c982') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000007', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000018' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000019', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000018' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000144', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000018' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000019', '050000000001', 'AST-C-02', 'common', '소프트웨어·서비스·시스템 인벤토리 유지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000019', '0.1', 'Asset management', '인벤토리 유지·관리를 통한 자산 관리 사각지대 해소 및 자산 수명주기 전반에 걸친 보안 대응력 확보', '조직의 소프트웨어·서비스·시스템 인벤토리가 생명주기에 걸쳐 최신으로 유지되고 관리되어야 한다. 적용 범위, 책임자, 수행 시점·주기, 승인·예외 기준과 이행 기록을 정의하고 주기적으로 검토해야 한다.', '조직이 소유하거나 운영하는 모든 소프트웨어, 서비스 및 정보시스템에 적용한다. 비적용 판단 시 대상, 근거, 관련 위험과 승인자를 기록한다.', '정보자산 관리책임자 / IT 운영부서', '소프트웨어 개발부서, 외부 서비스 구매·계약부서', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 자산과 데이터 흐름을 식별해 소유자·중요도·상태·수명주기를 기록하고 변경 시 최신성을 검증한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 조직의 업무특성에 따라 정보자산 분류기준을 수립하여 관리체계 범위 내 모든 정보자산을 식별·분류하고, 중요도를 산정한 후 그 목록을 최신으로 관리하여야 한다. / 정보자산의 용도와 중요도에 따른 취급 절차 및 보호대책을 수립·이행하고, 자산별 책임소재를 명확히 정의하여 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '4) 소프트웨어·서비스·시스템 인벤토리 유지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '정보자산·개인정보 자산 분류 기준, 정보자산·개인정보 자산 목록, 자산소유자 지정표, 구성도·데이터 흐름도, 변경·반출·폐기 기록, 자산 정기 검토 결과', ARRAY['1.2.1', '2.1.3']::text[], ARRAY['ID.AM-02']::text[], NULL, NULL, '21ad8c8b8979f961d1564a7b0e16dfe59cff5efff052d0d27e8b2029c2d3b7b0') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000007', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000019' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000019', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000019' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000145', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000019' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000020', '050000000001', 'AST-C-03', 'common', '공급자 제공 서비스 인벤토리 유지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000020', '0.1', 'Asset management', '제3자(Third-Party) 공급망 위험을 식별하여 적절한 보호대책을 마련하고 법적 의무를 준수한다.', '조직은 다음을 운영 목표로 정한다: 공급자 제공 서비스 인벤토리 유지. 이를 위해 2.3.1 외부자 현황 관리, 3.3.2 개인정보 처리 업무 위탁에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 ID.AM-04 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함되고 개인정보를 처리하는 적용 범위에 포함된 정보·데이터·하드웨어·소프트웨어·서비스 및 관련 흐름에 적용한다. 비적용 시 처리현황·법적 근거·위험평가와 승인자를 기록한다.', '정보자산 관리책임자 / IT 운영부서', '구매·계약 관리 부서, 법무·컴플라이언스 부서, IT운영·클라우드 관리 부서, 정보보호 부서, 외주·위탁 사업 담당 부서', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 자산과 데이터 흐름을 식별해 소유자·중요도·상태·수명주기를 기록하고 변경 시 최신성을 검증한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 업무의 일부(개인정보취급, 정보보호, 정보시스템 운영 또는 개발 등)를 외부에 위탁하거나 외부의 시설 또는 서비스(집적정보통신시설, 클라우드 서비스, 애플리케이션 서비스 등)를 이용하는 경우 그 현황을 식별하고 법적 요구사항 및 외부 조직·서비스로부터 발생되는 위험을 파악하여 적절한 보호대책을 마련하여야 한다. / 개인정보 처리업무를 제3자에게 위탁하는 경우 위탁하는 업무의 내용과 수탁자 등 관련사항을 공개하여야 한다. 또한 재화 또는 서비스를 홍보하거나 판매를 권유하는 업무를 위탁하는 경우 위탁하는 업무의 내용과 수탁자를 정보주체에게 알려야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 관리체계 범위 내에서 발생하고 있는 업무 위탁 및 외부 시설·서비스의 이용 현황을 식별하고 있는가?
  2) 업무 위탁 및 외부 시설·서비스의 이용에 따른 법적 요구사항과 위험을 파악하고 적절한 보호대책을 마련하고 있는가?
  3) 개인정보 처리업무를 제3자에게 위탁(재위탁 포함)하는 경우 인터넷 홈페이지 등에 위탁하는 업무의 내용과 수탁자를 현행화하여 공개하고 있는가?
  4) 공급자 제공 서비스 인벤토리 유지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '외부 위탁 및 외부 시설·서비스 현황 외부 위탁 계약서 위험분석 보고서 및 보호대책 위탁 보안관리 지침, 체크리스트 개인정보 처리방침 개인정보 수집 양식 개인정보 처리 위탁 계약서', ARRAY['2.3.1', '3.3.2']::text[], ARRAY['ID.AM-04']::text[], NULL, NULL, '5f8660a1ca0266f72a4dae96676ccf033fffec02b24064fc6a524f576ba89daf') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000042', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000020' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000094', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000020' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000147', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000020' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000021', '050000000001', 'AST-C-04', 'common', '자산 우선순위화', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000021', '0.1', 'Asset management', '중요도·분류·조직의 임무에 미치는 영향을 종합적으로 고려하여 자산의 우선순위를 결정한다.', '비즈니스 영향도를 기반으로 자산 평가 기준을 수립하고, 평가에 따른 자산별 중요도 등급을 부여한다. 핵심 자산 중심으로 보안 자원을 우선 배분하고 보호대책을 마련한다. 중요도의 정기 재평가에 관한 정책·절차·기술적 조치를 수립·이행한다.', 'NIST Organizational Profile의 적용 범위에 포함된 정보·데이터·하드웨어·소프트웨어·서비스 및 관련 흐름에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '정보자산 관리책임자 / IT 운영부서', '업무부서 자산소유자, 정보보호, 구매·계약, 개발·운영, 개인정보보호', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 자산과 데이터 흐름을 식별해 소유자·중요도·상태·수명주기를 기록하고 변경 시 최신성을 검증한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 조직의 업무특성에 따라 정보자산 분류기준을 수립하여 관리체계 범위 내 모든 정보자산을 식별·분류하고, 중요도를 산정한 후 그 목록을 최신으로 관리하여야 한다. / 정보자산의 용도와 중요도에 따른 취급 절차 및 보호대책을 수립·이행하고, 자산별 책임소재를 명확히 정의하여 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보자산의 분류기준을 수립하고 정보보호 및 개인정보보호 관리체계 범위 내의 모든 자산을 식별하여 목록으로 관리하고 있는가?
  2) 식별된 정보자산에 대하여 법적 요구사항 및 업무에 미치는 영향 등을 고려하여 중요도를 결정하고 보안등급을 부여하고 있는가?
  3) 정기적으로 정보자산 현황을 조사하여 정보자산목록을 최신으로 유지하고 있는가?
  4) 자산을 중요도·분류·미션 영향으로 우선순위화의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '정보자산·데이터 목록, 자산소유자 지정표, 구성도·데이터 흐름도, 변경·반출·폐기 기록, 정기 검토 결과. ISMS-P 1.2.1, 2.1.3 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['1.2.1', '2.1.3']::text[], ARRAY['ID.AM-05']::text[], NULL, NULL, 'bc801944d6ab4a03544083df2cff4fe4d86ae6fc033591a2f79bcee41688971f') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000007', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000021' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000019', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000021' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000148', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000021' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000022', '050000000001', 'AST-C-05', 'common', '데이터·메타데이터 인벤토리 유지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000022', '0.1', 'Asset management', '조직 내 처리·보관되는 중요 데이터 및 메타데이터의 최신성을 확보함으로써 비인가 유출 및 개인정보 침해 위험을 예방하고, 법적·규제 준수의무 이행 및 데이터 보호 통제의 실효성을 확보한다.', '저장·처리되는 데이터의 현황을 식별하고 목록화한다. 이때 업무 절차와 흐름을 파악하여 문서화하고 정기적으로 검토하여 최신성을 유지한다.', 'NIST Organizational Profile의 적용 범위에 포함되고 개인정보를 처리하는 적용 범위에 포함된 정보·데이터·하드웨어·소프트웨어·서비스 및 관련 흐름에 적용한다. 비적용 시 처리현황·법적 근거·위험평가와 승인자를 기록한다.', '정보자산 관리책임자 / IT 운영부서', '데이터 관리 부서(DBA/데이터 엔지니어), IT운영 부서, 정보보호 부서, 법무·개인정보보호 부서', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 자산과 데이터 흐름을 식별해 소유자·중요도·상태·수명주기를 기록하고 변경 시 최신성을 검증한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 수집·보유하는 개인정보의 항목, 보유량, 처리 목적 및 방법, 보유기간 등 현황을 정기적으로 관리하여야 하며, 공공기관의 경우 이를 법률에서 정한 관계기관의 장에게 등록하여야 한다. / 관리체계 전 영역에 대한 정보서비스 및 개인정보 처리 현황을 분석하고 업무 절차와 흐름을 파악하여 문서화하며, 이를 주기적으로 검토하여 최신성을 유지하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 수집·보유하고 있는 개인정보의 항목, 보유량, 처리 목적 및 방법, 보유기간 등 현황을 정기적으로 관리하고 있는가?
  2) 공공기관이 개인정보파일을 운용하거나 변경하는 경우 관련된 사항을 법률에서 정한 관계기관의 장에게 등록하고 있는가?
  3) 공공기관은 개인정보파일의 보유 현황을 개인정보 처리방침에 공개하고 있는가?
  4) 데이터·메타데이터 인벤토리 유지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
  ※ 2~3번 질문은 공공기관 또는 해당 법적 의무가 적용되는 조직에 한해 평가한다.', '개인정보 현황표 개인정보 흐름표·흐름도 개인정보파일 등록 현황 및 관리대장 개인정보 처리방침 정보서비스 흐름표·흐름도 데이터/메타데이터 관리 지침 정기 데이터 실태 점검 보고서', ARRAY['3.2.1', '1.2.2', '3.5.1']::text[], ARRAY['ID.AM-07']::text[], NULL, NULL, '93ac87f4bd8900e0282c78c1996f5d5bb9e7f8e6deaefa313872a2c87a123334') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000088', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000022' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000008', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000022' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000099', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000022' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000149', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000022' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000023', '050000000001', 'AST-C-06', 'common', '소프트웨어 수명주기 관리', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000023', '0.1', 'Asset management', '소프트웨어를 위험 수준과 Lifecycle 상태에 따라 유지보수하고 적시에 교체하거나 제거하여 노후·취약·불필요 소프트웨어로 인한 위험을 통제한다.', '조직은 소프트웨어 수명주기 관리를 통한 노후·취약 자산 위험 감소를 위해 소프트웨어 현황을 식별하고 보안 패치·업데이트 적용 여부를 주기적으로 모니터링한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 수명주기 통제 목표가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile 적용 범위에 포함된 서버, PC, 모바일, 상용/자체 개발 소프트웨어, 오픈소스 라이브러리 및 개발·운영 환경 전체에 적용하며, 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '정보자산 관리책임자 / IT 운영부서', 'IT운영·시스템 관리 부서, 소프트웨어 개발·DevOps 부서, 정보보호 부서, 구매·자산관리 부서, 일반 임직원(사용자)', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 자산과 데이터 흐름을 식별해 소유자·중요도·상태·수명주기를 기록하고 변경 시 최신성을 검증한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보시스템 관련 자산의 모든 변경내역을 관리할 수 있도록 절차를 수립·이행하고, 변경 전 시스템의 성능 및 보안에 미치는 영향을 분석하여야 한다. / 소프트웨어, 운영체제, 보안시스템 등의 취약점으로 인한 침해사고를 예방하기 위하여 최신 패치를 적용하여야 한다. 다만 서비스 영향을 검토하여 최신 패치 적용이 어려울 경우 별도의 보완대책을 마련하여 이행하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보시스템 관련 자산(하드웨어, 운영체제, 상용 소프트웨어 패키지 등) 변경에 관한 절차를 수립·이행하고 있는가?
  2) 정보시스템 관련 자산 변경을 수행하기 전 성능 및 보안에 미치는 영향을 분석하고 있는가?
  3) 서버, 네트워크시스템, 보안시스템, PC 등 자산별 특성 및 중요도에 따라 운영체제 (OS)와 소프트웨어의 패치관리 정책 및 절차를 수립·이행하고 있는가?
  4) 소프트웨어 Lifecycle 관리를 통한 노후·취약·불필요 소프트웨어 위험 감소의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '소프트웨어 관리 지침, 소프트웨어 인벤토리 관리대장, 소프트웨어 설치·변경 승인 이력, 불필요 SW 삭제 및 보안 패치 적용 내역, 정기 SW 라이선스 및 버전 점검 보고서', ARRAY['2.9.1', '2.10.8', '2.9.7', '1.2.1']::text[], ARRAY['PR.PS-02']::text[], NULL, NULL, 'f1b72925d09cbf7cc50984943ac9eb9ffdcb60a09ffc2297b062cd52a0d41fde') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000074', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000023' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000027', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000023' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000080', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000023' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000007', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000023' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000182', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000023' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000024', '050000000001', 'AST-C-07', 'common', '하드웨어 수명주기 관리', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000024', '0.1', 'Asset management', '하드웨어를 위험 수준과 Lifecycle 상태에 따라 유지보수하고 적시에 교체하거나 제거하여 노후·취약·불필요 하드웨어로 인한 위험을 통제한다.', '조직은 다음을 운영 목표로 정한다: 하드웨어 Lifecycle 관리를 통한 노후·취약·불필요 자산의 위험 감소. 이를 위해 2.1.3 정보자산 관리, 2.9.7 정보자산의 재사용 및 폐기, 1.2.1 정보자산 식별에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 PR.PS-03 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 정보·데이터·하드웨어·소프트웨어·서비스 및 관련 흐름에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '정보자산 관리책임자 / IT 운영부서', '업무부서 자산소유자, 정보보호, 구매·계약, 개발·운영, 개인정보보호', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 자산과 데이터 흐름을 식별해 소유자·중요도·상태·수명주기를 기록하고 변경 시 최신성을 검증한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보자산의 용도와 중요도에 따른 취급 절차 및 보호대책을 수립·이행하고, 자산별 책임소재를 명확히 정의하여 관리하여야 한다. / 정보자산의 재사용과 폐기 과정에서 개인정보 및 중요정보가 복구·재생되지 않도록 안전한 재사용 및 폐기 절차를 수립·이행하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보자산의 보안등급에 따른 취급절차(생성·도입, 저장, 이용, 파기) 및 보호대책을 정의하고 이행하고 있는가?
  2) 식별된 정보자산에 대하여 책임자 및 관리자를 지정하고 있는가?
  3) 정보자산의 안전한 재사용 및 폐기에 대한 절차를 수립·이행하고 있는가?
  4) 하드웨어 Lifecycle 관리를 통한 노후·취약·불필요 자산의 위험 감소의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '정보자산·데이터 목록, 자산소유자 지정표, 구성도·데이터 흐름도, 변경·반출·폐기 기록, 정기 검토 결과. ISMS-P 2.1.3, 2.9.7, 1.2.1 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.1.3', '2.9.7', '1.2.1']::text[], ARRAY['PR.PS-03']::text[], NULL, NULL, 'b5fe1e725a6a597f0e74e2681ee082db21923c7d3475b9fb31adf997bbd93cca') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000019', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000024' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000080', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000024' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000007', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000024' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000183', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000024' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000025', '050000000001', 'AST-E-01', 'enhancement', '승인된 네트워크 통신·데이터 흐름 표현 유지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000025', '0.1', 'Asset management', '승인된 네트워크 통신과 내·외부 데이터 흐름이 식별·문서화되고 변경 시 최신 상태로 유지된다.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: 승인된 네트워크 통신·데이터 흐름 표현 유지. 네트워크 구성도와 데이터 흐름도에 자산·서비스·인터페이스·출발지/목적지·프로토콜·포트·데이터 유형·승인자를 기록하고 변경관리와 정기 검토로 최신성을 유지한다.', 'NIST Organizational Profile의 적용 범위에 포함된 정보·데이터·하드웨어·소프트웨어·서비스 및 관련 흐름에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '정보자산 관리책임자 / IT 운영부서', '업무부서 자산소유자, 정보보호, 구매·계약, 개발·운영, 개인정보보호', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 네트워크 구성도와 데이터 흐름도에 자산·서비스·인터페이스·출발지/목적지·프로토콜·포트·데이터 유형·승인자를 기록하고 변경관리와 정기 검토로 최신성을 유지한다. 3) 자산과 데이터 흐름을 식별해 소유자·중요도·상태·수명주기를 기록하고 변경 시 최신성을 검증한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 승인된 네트워크 통신·데이터 흐름 표현 유지 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(네트워크 구성도와 데이터 흐름도에 자산·서비스·인터페이스·출발지/목적지·프로토콜·포트·데이터 유형·승인자를 기록하고 변경관리와 정기 검토로 최신성을 유지한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?', '정보자산·데이터 목록, 자산소유자 지정표, 구성도·데이터 흐름도, 변경·반출·폐기 기록, 정기 검토 결과. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['1.2.2', '2.6.1']::text[], ARRAY['ID.AM-03']::text[], '1.2.2는 업무·개인정보 흐름 문서화를, 2.6.1은 네트워크 접근경로 식별·분리·통제를 요구하지만 승인된 통신경로와 내·외부 데이터 흐름을 기술적으로 표현하고 변경 시 최신 상태로 유지하는 요구는 충분하지 않다.', 'ID.AM-03 - 조직의 네트워크 통신·내외부 데이터 흐름이 표현·관리됨', 'ce9d046c4605996680eb6cb8a144f219cc7d16e1229c84d2f2a6ef124fdc690b') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000008', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000025' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000059', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000025' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000146', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000025' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000026', '050000000001', 'AST-E-02', 'enhancement', '통합 자산·데이터 수명주기', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000026', '0.1', 'Asset management', '모든 자산·데이터의 도입부터 종료까지 관리책임과 보호조치를 일관되게 유지하여 관리 공백과 재사용·폐기 시 정보 유출을 방지한다.', '시스템·하드웨어·소프트웨어·서비스·데이터의 수명주기별 책임자와 보안등급별 취급절차를 정한다. 도입부터 변경·이전·종료까지 보호대책과 승인·목록 갱신을 일관되게 수행한다. 수리·재사용·자체 또는 외부 폐기 시 저장정보를 보호하고 중요정보의 복구 불가능한 제거를 확인·기록한다.', '대상: 자산·서비스·데이터를 도입·개발·운영·이전·재사용·폐기하는 모든 과정. 발생 시점: 새 제품·서비스 도입, 운영 배포, 조직 내 이전, 수리·반납·계약 종료·보존기간 만료. 법적 조건: 개인정보는 법 제21조의 파기·법정 보존 예외, 제29조의 안전조치를 적용한다. 위탁 종료 시 반환·삭제 범위는 실제 위탁계약과 법정 보존 의무를 함께 판단한다.', '정보자산 관리책임자 / IT 운영부서', '자산·데이터 소유자(수명주기 승인), 개발·IT(배포·이전·소거), 구매·총무(도입·반납), 개인정보보호·법무(보존·위탁 종료), 공급자·폐기업체(종료 이행)', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 전 자산 유형을 대상으로 도입부터 폐기까지 단계, 승인기준, 소유자, 상태 기록과 검증 절차를 하나의 수명주기 체계로 통합한다. 3) 자산과 데이터 흐름을 식별해 소유자·중요도·상태·수명주기를 기록하고 변경 시 최신성을 검증한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 통합 자산·데이터 수명주기 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(전 자산 유형을 대상으로 도입부터 폐기까지 단계, 승인기준, 소유자, 상태 기록과 검증 절차를 하나의 수명주기 체계로 통합한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?', '통제 고유 증적: 단계별 보안 확인표, 자산·데이터 이동 이력, 미등록·중복 자산 조사, 배포 승인, 종료·소거 검증 [2.1.3 정보자산 관리] 책임자·관리자 지정표, 등급별 취급절차, 도입·저장·이용·파기 기록 [2.9.7 정보자산의 재사용 및 폐기] 재사용·폐기·수리 절차, 소거 검증·폐기대장, 외부 폐기계약·확인서, 반출·수리 기록', ARRAY['2.1.3', '2.9.7', '3.4.1']::text[], ARRAY['ID.AM-08']::text[], '비개인정보 데이터까지 포함하는 전 범위와 도입·운영·변경·유지보수·재사용·폐기 단계를 연결한 통합 수명주기 관리체계가 명시되어 있지 않다.', 'ID.AM-08 - 시스템·HW·SW·서비스·데이터가 수명주기 전반에서 관리됨', 'b3689a02a64e205d8514d49319a171dacaebf2b674a6e64dd67be0710e058e0c') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000019', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000026' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000080', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000026' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000097', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000026' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000150', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000026' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000027', '050000000001', 'CON-C-01', 'common', '신뢰할 수 있는 백업의 확보와 데이터 복구 가능성 보장', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000027', '0.1', 'Continuity', '백업의 기밀성·무결성·가용성과 복구절차의 신뢰성을 확보하여 중요 데이터를 필요한 시점에 정확하게 복원할 수 있게 한다.', '중요도와 복구목표에 따라 백업 대상·주기·방법·책임 및 복구절차를 정하여 이행한다. 백업과 암호키의 접근을 통제하고 중요정보 백업매체를 물리적으로 떨어진 장소에 소산한다. 정기 복구시험으로 백업의 완전성·정확성과 복구 가능성을 검증하고 실패·누락 및 절차상 문제를 개선한다.', '대상: 손실 시 복구가 필요한 인증범위의 업무 데이터·시스템 구성·운영 문서. 발생 시점: 정기 백업, 중요 변경 전후, 백업 실패, 정기 복원시험 및 실제 복구. 법적 조건: 개인정보 처리 시 법 제29조의 안전조치와 적용되는 재해·재난 대비 요건을 반영한다. 개인정보가 든 백업의 보유·파기도 목적·법정 보존기간과 맞춘다.', '업무연속성/재해복구 책임자', '백업·DB·인프라 운영(작업·복원), 업무·데이터 소유자(정확성·목표), 보안·키관리(보호), DR·외부 보관사(소산), 개인정보보호부서(보유·파기)', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 업무영향분석을 바탕으로 복구목표·우선순위·절차·연락체계를 정하고 정기 시험과 결과 개선을 수행한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보시스템의 가용성과 데이터 무결성을 유지하기 위하여 백업 대상, 주기, 방법, 보관장소, 보관기간, 소산 등의 절차를 수립·이행하여야 한다. 아울러 사고 발생 시 적시에 복구할 수 있도록 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 백업 대상, 주기, 방법, 절차 등이 포함된 백업 및 복구절차를 수립·이행하고 있는가?
  2) 백업된 정보의 완전성과 정확성, 복구절차의 적절성을 확인하기 위하여 정기적으로 복구 테스트를 실시하고 있는가?
  3) 중요정보가 저장된 백업매체의 경우 재해·재난에 대처할 수 있도록 백업매체를 물리적으로 떨어진 장소에 소산하고 있는가?
  4) 신뢰할 수 있는 백업의 확보와 데이터 복구 가능성 보장의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '통제 고유 증적: 백업 목록·주기·복구목표, 성공·실패 및 재처리 로그, 권한·분리 보관 설정, 복원시험·업무 검증 [2.9.3 백업 및 복구관리] 백업·복구정책, 작업·실패조치 로그, 정기 복구시험 결과, 소산·보관 기록', ARRAY['2.9.3']::text[], ARRAY['PR.DS-11']::text[], NULL, NULL, 'aefb461f0c60eb7fecb538eb18e5307f12ec15cff0d3ecab3f4f73a68e0bcd5f') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000076', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000027' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000176', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000027' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000028', '050000000001', 'CON-C-02', 'common', '정상·비정상 상황에서 기술 인프라의 요구 복원력 유지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000028', '0.1', 'Continuity', '장애·재해와 정상 운영 상황 모두에서 핵심 서비스의 가용성을 유지하고 검증된 백업·복구체계로 목표 수준의 복원력을 확보한다.', '재해 유형과 업무영향을 분석하여 핵심 서비스의 복구목표시간·복구목표시점 및 복구계획을 수립한다. 이중화·대체 처리·백업·소산을 구현하고 성능·용량·장애를 지속 관리한다. 정기 복구시험으로 백업의 신뢰성과 정상·비정상 상황의 복원력을 검증한다. 장애 원인과 시험 결과·환경 변화를 기록하여 재발방지대책과 복구계획을 보완한다.', '대상: 중단이 핵심 서비스에 영향을 주는 인프라·시스템과 외부 의존 서비스. 발생 시점: 설계·도입·용량 변경, 장애·공격·재난, 정기 전환·복구시험. 조건별 요구: 개인정보시스템은 법 제29조 및 적용되는 재해·재난 대비 조치를 반영한다. 필요한 이중화 수준은 업무영향·RTO·RPO·계약상 가용성으로 정한다.', '업무연속성/재해복구 책임자', '연속성·DR 담당(영향·목표·훈련), 인프라·네트워크·DB(복원력), 업무 소유자(업무 검증), 시설·공급자(전원·회선·대체자원), 보안부서(공격 시나리오)', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 업무영향분석을 바탕으로 복구목표·우선순위·절차·연락체계를 정하고 정기 시험과 결과 개선을 수행한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보시스템의 가용성 보장을 위하여 성능 및 용량 요구사항을 정의하고 현황을 지속적으로 모니터링하여야 하며, 장애 발생 시 효과적으로 대응하기 위한 탐지·기록·분석·복구·보고 등의 절차를 수립·관리하여야 한다. / 정보시스템의 가용성과 데이터 무결성을 유지하기 위하여 백업 대상, 주기, 방법, 보관장소, 보관기간, 소산 등의 절차를 수립·이행하여야 한다. 아울러 사고 발생 시 적시에 복구할 수 있도록 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보시스템의 가용성 보장을 위하여 성능 및 용량을 지속적으로 모니터링할 수 있는 절차를 수립·이행하고 있는가?
  2) 정보시스템 성능 및 용량 요구사항(임계치)을 초과하는 경우에 대한 대응절차를 수립· 이행하고 있는가?
  3) 정보시스템 장애를 즉시 인지하고 대응하기 위한 절차를 수립·이행하고 있는가?
  4) 정상·비정상 상황에서 기술 인프라의 요구 복원력 유지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '통제 고유 증적: 단일 장애점 분석, 이중화·대체처리 구성, RTO·RPO, 전환·백업·복구시험, 결함 개선 [2.9.2 성능 및 장애관리] 성능·용량 기준·추이·경보, 장애 티켓·보고서, 원인분석·재발방지 조치 [2.9.3 백업 및 복구관리] 백업·복구정책, 작업·실패조치 로그, 정기 복구시험 결과, 소산·보관 기록 [2.12.1 재해·재난 대비 안전조치] 재해유형·업무영향분석, 핵심 시스템 목록, 승인 RTO·RPO, 복구계획·비상연락망 [2.12.2 재해 복구 시험 및 개선] 복구 시험계획·결과, 목표 대비 실적, 실패·개선 기록, 복구계획 개정', ARRAY['2.9.2', '2.9.3', '2.12.1', '2.12.2']::text[], ARRAY['PR.IR-03']::text[], NULL, NULL, '79fb44ee754b57482bd454da65279c0d248edebd381a83d15cddcf1da8260c71') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000075', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000028' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000076', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000028' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000034', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000028' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000035', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000028' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000179', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000028' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000029', '050000000001', 'CON-C-03', 'common', '적정 자원 용량 확보를 통한 시스템·서비스 가용성 보장', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000029', '0.1', 'Continuity', '업무 수요에 맞는 자원 용량과 성능을 확보하고 장애의 신속한 해소·재발방지로 서비스 가용성을 유지한다.', '시스템·서비스에 필요한 자원 용량과 성능 임계치를 정하고 지속적으로 모니터링한다. 수요 변화와 예측 결과에 따라 자원을 조정하고 임계치 초과·장애에 신속히 대응한다. 조치 결과를 기록하고 중대한 장애의 원인을 분석하여 재발방지대책을 이행한다.', '대상: 업무서비스의 처리·저장·네트워크·전력 자원을 운영하거나 클라우드 용량을 할당하는 경우. 발생 시점: 수요 증가·캠페인·계절 피크·신규 서비스, 임계치 초과와 장애. 조건별 요구: SLA·거래 처리량 등 계약 목표를 용량 기준으로 반영한다. 개인정보 처리서비스에는 법 제29조의 훼손·손실 방지를 위한 가용성 조치를 함께 검토한다.', '업무연속성/재해복구 책임자', '인프라·클라우드·네트워크(용량·경보), 업무·서비스부서(수요), 재무·구매(증설), 공급자(할당량·지원), 장애관리(조치·재발방지)', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 업무영향분석을 바탕으로 복구목표·우선순위·절차·연락체계를 정하고 정기 시험과 결과 개선을 수행한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보시스템의 가용성 보장을 위하여 성능 및 용량 요구사항을 정의하고 현황을 지속적으로 모니터링하여야 하며, 장애 발생 시 효과적으로 대응하기 위한 탐지·기록·분석·복구·보고 등의 절차를 수립·관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보시스템의 가용성 보장을 위하여 성능 및 용량을 지속적으로 모니터링할 수 있는 절차를 수립·이행하고 있는가?
  2) 정보시스템 성능 및 용량 요구사항(임계치)을 초과하는 경우에 대한 대응절차를 수립· 이행하고 있는가?
  3) 정보시스템 장애를 즉시 인지하고 대응하기 위한 절차를 수립·이행하고 있는가?
  4) 적정 자원 용량 확보를 통한 시스템·서비스 가용성 보장의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '통제 고유 증적: 용량 기준·추세·예측, 임계치 경보, 증설·조정 승인, 장애 조치·원인분석 [2.9.2 성능 및 장애관리] 성능·용량 기준·추이·경보, 장애 티켓·보고서, 원인분석·재발방지 조치', ARRAY['2.9.2']::text[], ARRAY['PR.IR-04']::text[], NULL, NULL, 'c3ab93193f354acca5f5f9dc7c15a4bf3c0dcaf2aa59033bacec9a638dfe5d05') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000075', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000029' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000180', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000029' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000030', '050000000001', 'CON-C-04', 'common', '승인되고 일관된 대외 커뮤니케이션을 통한 정확한 복구 정보 제공과 신뢰 보호', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000030', '0.1', 'Continuity', '승인되고 일관된 복구 정보와 적시 통지·신고를 통해 관계자의 신뢰와 알 권리를 보호하고 사고 대응·재발방지의 책임성을 확보한다.', '사고에 신속히 대응하고 승인권자·채널·메시지 기준에 따라 확인된 복구 현황을 대외 공개한다. 일반 공지와 법정 통지·신고를 구분하여 대상·내용·기한을 준수하고 전달 이력을 관리한다. 사고 원인과 조치 결과를 분석·보고·공유하고 재발방지대책과 대응절차를 개선한다.', '대상: 사고 복구 현황을 이용자·언론·대중에게 공지해야 하거나 공지하기로 결정한 경우. 법적 조건: 개인정보 유출등을 알게 되면 법 제34조·시행령 제39·40조의 통지·신고 판단을 별도로 수행한다. 단순 홈페이지 공지가 개별 통지·기관 신고를 자동 대체하지 않는다. 발생 시점: 복구 착수·서비스 변경·주요 진척·복구 종료와 안내 정정 시.', '업무연속성/재해복구 책임자', '홍보·대외협력(공개 채널·문안), 사고대응·DR(확인 사실), 법무·CPO(법정 통지·공개범위), 고객지원(이용자 문의), 경영진(메시지 승인)', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 업무영향분석을 바탕으로 복구목표·우선순위·절차·연락체계를 정하고 정기 시험과 결과 개선을 수행한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 징후나 발생을 인지한 때에는 법적 통지 및 신고 의무를 준수하여야 하며, 절차에 따라 신속하게 대응 및 복구하고 사고분석 후 재발방지 대책을 수립하여 대응체계에 반영하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출의 징후 또는 발생을 인지한 경우 정의된 침해사고 대응 절차에 따라 신속하게 대응 및 보고가 이루어지고 있는가?
  2) 개인정보 침해사고 발생 시 관련 법령에 따라 정보주체 통지 및 관계기관 신고 절차를 이행하고 있는가?
  3) 침해사고가 종결된 후 사고의 원인을 분석하여 그 결과를 보고하고 관련 조직 및 인력과 공유하고 있는가?
  4) 승인되고 일관된 대외 커뮤니케이션을 통한 정확한 복구 정보 제공과 신뢰 보호의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '통제 고유 증적: 공지 승인권한·절차, 사실 검증·문안 승인, 게시·발송 이력, 통지·신고 판단·접수, 정정 기록 [2.11.5 사고 대응 및 복구] 사고 접수·대응·보고 일지, 통지·신고 판단·발송·접수, 원인분석·공유, 재발방지·절차 개정', ARRAY['2.11.5']::text[], ARRAY['RC.CO-04']::text[], NULL, NULL, '5e847045bc58c12ffb3c619adb2a14af59578307dad0e9d684389acce7a9eb3e') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000030' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000188', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000030' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000031', '050000000001', 'CON-C-05', 'common', '대응 단계와 연계된 복구 계획의 적시·체계적 실행', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000031', '0.1', 'Continuity', '사고대응과 복구계획의 연계를 통해 핵심 서비스를 복구목표에 맞게 재개하고 필요한 보고·통지 및 재발방지까지 일관되게 수행할 기반을 확보한다.', '재해·업무영향 분석과 복구목표에 따라 복구조직·연락망·실행절차를 포함한 계획을 수립한다. 사고대응 과정에서 복구 개시가 결정되면 역할과 순서를 공유하여 계획을 실행하고 진행상황을 조율·기록한다. 필요한 사고 보고와 법정 통지·신고를 이행한다. 종결 후 원인과 대응·복구 결과를 공유하고 재발방지대책과 절차를 개선한다.', '대상: 사고로 손상·중단된 서비스·시스템·데이터의 복구를 사고대응 과정에서 개시한 경우. 발생 시점: 대응 중 또는 이후 복구 개시 승인 시. 계획·연락체계는 평상시 준비한다. 법적 조건: 개인정보 유출이면 복구와 별개로 법 제34조의 통지·신고 기한을 관리하고, 서비스 연속성·보고 계약도 확인한다.', '업무연속성/재해복구 책임자', '사고지휘자(개시·조정), DR·IT·DB(계획 실행), 업무 소유자(우선순위·수용), 공급자(복구지원), CPO·법무(통지·계약)', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 업무영향분석을 바탕으로 복구목표·우선순위·절차·연락체계를 정하고 정기 시험과 결과 개선을 수행한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 징후나 발생을 인지한 때에는 법적 통지 및 신고 의무를 준수하여야 하며, 절차에 따라 신속하게 대응 및 복구하고 사고분석 후 재발방지 대책을 수립하여 대응체계에 반영하여야 한다. / 자연재해, 통신·전력 장애, 해킹 등 조직의 핵심 서비스 및 시스템의 운영 연속성을 위협할 수 있는 재해 유형을 식별하고, 유형별 예상 피해규모 및 영향을 분석하여야 한다. 또한 복구 목표시간, 복구 목표시점을 정의하고 복구 전략 및 대책, 비상시 복구 조직, 비상연락체계, 복구 절차 등 재해 복구체계를 구축하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출의 징후 또는 발생을 인지한 경우 정의된 침해사고 대응 절차에 따라 신속하게 대응 및 보고가 이루어지고 있는가?
  2) 개인정보 침해사고 발생 시 관련 법령에 따라 정보주체 통지 및 관계기관 신고 절차를 이행하고 있는가?
  3) 침해사고가 종결된 후 사고의 원인을 분석하여 그 결과를 보고하고 관련 조직 및 인력과 공유하고 있는가?
  4) 대응 단계와 연계된 복구 계획의 적시·체계적 실행의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '통제 고유 증적: 복구 개시 승인, 담당자 통보·권한, 단계별 실행일지, RTO·RPO 달성·예외 기록 [2.11.5 사고 대응 및 복구] 사고 접수·대응·보고 일지, 통지·신고 판단·발송·접수, 원인분석·공유, 재발방지·절차 개정 [2.12.1 재해·재난 대비 안전조치] 재해유형·업무영향분석, 핵심 시스템 목록, 승인 RTO·RPO, 복구계획·비상연락망', ARRAY['2.11.5', '2.12.1']::text[], ARRAY['RC.RP-01']::text[], NULL, NULL, '9a4df9b617c786fdb7107d0820f1057b91fe83fe22ea341b86114c118c777484') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000031' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000034', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000031' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000189', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000031' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000032', '050000000001', 'CON-C-06', 'common', '위험·업무 영향 기반의 효과적이고 우선순위화된 복구 수행', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000032', '0.1', 'Continuity', '업무 영향·위험·자원에 맞는 복구 우선순위로 핵심 서비스를 효과적으로 회복하고 사고 통지·재발방지를 포함한 대응의 완결성을 확보한다.', '재해·업무영향 분석과 복구목표를 바탕으로 복구 대상·범위·의존성·우선순위를 정한다. 가용 자원과 상황 변화를 평가하여 복구조치를 선택·수행하고 계획 변경을 승인·기록한다. 사고 대응·보고와 적용되는 법정 통지·신고를 이행한다. 원인과 복구 결과를 분석·공유하여 재발방지대책과 복구계획을 개선한다.', '대상: 사고·재난 이후 여러 복구 대상·방법 또는 제한된 자원의 배분을 결정하는 경우. 발생 시점: 초기 복구 계획과 자원 부족·영향 확대로 계획을 수정할 때. 조건별 요구: RTO·RPO, 핵심 업무·이용자 영향, 계약상 복구·통보 의무를 우선순위 결정에 반영한다. 개인정보 유출 통지·신고는 복구순서와 독립적으로 기한을 관리한다.', '업무연속성/재해복구 책임자', 'DR·사고지휘자(선택·범위), 업무 소유자(영향·우선순위), IT·공급자(의존성·자원), 경영진(중요 변경), 법무·CPO(계약·통지)', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 업무영향분석을 바탕으로 복구목표·우선순위·절차·연락체계를 정하고 정기 시험과 결과 개선을 수행한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 징후나 발생을 인지한 때에는 법적 통지 및 신고 의무를 준수하여야 하며, 절차에 따라 신속하게 대응 및 복구하고 사고분석 후 재발방지 대책을 수립하여 대응체계에 반영하여야 한다. / 자연재해, 통신·전력 장애, 해킹 등 조직의 핵심 서비스 및 시스템의 운영 연속성을 위협할 수 있는 재해 유형을 식별하고, 유형별 예상 피해규모 및 영향을 분석하여야 한다. 또한 복구 목표시간, 복구 목표시점을 정의하고 복구 전략 및 대책, 비상시 복구 조직, 비상연락체계, 복구 절차 등 재해 복구체계를 구축하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출의 징후 또는 발생을 인지한 경우 정의된 침해사고 대응 절차에 따라 신속하게 대응 및 보고가 이루어지고 있는가?
  2) 개인정보 침해사고 발생 시 관련 법령에 따라 정보주체 통지 및 관계기관 신고 절차를 이행하고 있는가?
  3) 침해사고가 종결된 후 사고의 원인을 분석하여 그 결과를 보고하고 관련 조직 및 인력과 공유하고 있는가?
  4) 위험·업무 영향 기반의 효과적이고 우선순위화된 복구 수행의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '통제 고유 증적: 복구 대상·의존성·우선순위표, 조치 선정근거, 자원 배정·변경 승인, 수행·진척 기록 [2.11.5 사고 대응 및 복구] 사고 접수·대응·보고 일지, 통지·신고 판단·발송·접수, 원인분석·공유, 재발방지·절차 개정 [2.12.1 재해·재난 대비 안전조치] 재해유형·업무영향분석, 핵심 시스템 목록, 승인 RTO·RPO, 복구계획·비상연락망', ARRAY['2.11.5', '2.12.1']::text[], ARRAY['RC.RP-02']::text[], NULL, NULL, 'cbcd81da6fe0bb95cacb861c5769ac5a0e9b60b087f47bc249b3a09fca8c4808') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000032' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000034', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000032' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000190', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000032' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000033', '050000000001', 'CON-C-07', 'common', '오염·손상되지 않은 신뢰 가능한 복원 자산을 사용한 안전한 복구 보장', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000033', '0.1', 'Continuity', '백업과 복원 자산의 신뢰성·무결성 및 복구절차의 실효성을 확보하여 오염·손상된 자산의 재사용과 복구 실패를 방지한다.', '백업·복구절차에 따라 복원 자산을 유지하고 중요정보 백업매체를 원격지에 소산한다. 복원에 사용하기 전 백업·이미지·도구의 출처·무결성·침해 흔적을 검증하고 부적합 자산을 배제한다. 정기 복구시험으로 백업의 완전성·정확성과 절차를 확인한다. 시험 결과와 환경·법률 변화를 반영하여 복구전략과 보호대책을 개선한다.', '대상: 백업·스냅샷·이미지·설치매체·구성파일을 실제 복구 또는 복구시험에 사용하는 경우. 발생 시점: 복원 자산을 운영환경에 적용하기 전, 백업 오염·변조 의심 시. 조건별 요구: 개인정보 포함 백업은 법 제29조에 맞는 접근·무결성 보호와 보유기간 관리를 적용한다. 백업 성공 로그만으로 무결성 확인을 대신하지 않는다.', '업무연속성/재해복구 책임자', '백업·DB·DR 운영(복원본 선택), 보안·포렌식(침해 흔적), 자산·공급자(출처·서명), 업무 소유자(정확성 검증)', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 업무영향분석을 바탕으로 복구목표·우선순위·절차·연락체계를 정하고 정기 시험과 결과 개선을 수행한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보시스템의 가용성과 데이터 무결성을 유지하기 위하여 백업 대상, 주기, 방법, 보관장소, 보관기간, 소산 등의 절차를 수립·이행하여야 한다. 아울러 사고 발생 시 적시에 복구할 수 있도록 관리하여야 한다. / 재해 복구 전략 및 대책의 적정성을 정기적으로 시험하여 시험결과, 정보시스템 환경변화, 법규 등에 따른 변화를 반영하여 복구전략 및 대책을 보완하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 백업 대상, 주기, 방법, 절차 등이 포함된 백업 및 복구절차를 수립·이행하고 있는가?
  2) 백업된 정보의 완전성과 정확성, 복구절차의 적절성을 확인하기 위하여 정기적으로 복구 테스트를 실시하고 있는가?
  3) 중요정보가 저장된 백업매체의 경우 재해·재난에 대처할 수 있도록 백업매체를 물리적으로 떨어진 장소에 소산하고 있는가?
  4) 오염·손상되지 않은 신뢰 가능한 복원 자산을 사용한 안전한 복구 보장의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '통제 고유 증적: 복원본 식별·출처, 해시·서명 확인, 악성코드·침해 흔적 검사, 격리·대체본 결정, 복원시험 [2.9.3 백업 및 복구관리] 백업·복구정책, 작업·실패조치 로그, 정기 복구시험 결과, 소산·보관 기록 [2.12.2 재해 복구 시험 및 개선] 복구 시험계획·결과, 목표 대비 실적, 실패·개선 기록, 복구계획 개정', ARRAY['2.9.3', '2.12.2']::text[], ARRAY['RC.RP-03']::text[], '현행 ISMS-P 매핑은 복원 전 백업·이미지·도구의 출처와 무결성, 침해 흔적 검증을 직접 요구하지 않는다.', NULL, 'da4ef631c306b387da66c8af32d792cbefdee069de3460c1bba0f558fd989c6a') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000076', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000033' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000035', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000033' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000191', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000033' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000034', '050000000001', 'CON-C-08', 'common', '핵심 업무와 잔여 위험을 반영한 안전하고 지속 가능한 사고 후 운영 상태 수립', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000034', '0.1', 'Continuity', '핵심 업무의 복구목표와 잔여 보안위험을 함께 고려하여 사고 후 안전하고 지속 가능한 운영 상태를 확보한다.', '재해·업무영향을 분석하여 핵심 서비스와 복구목표시간·복구목표시점을 정하고 복구계획을 수립·이행한다. 업무 중요도와 잔여 보안위험을 고려하여 운영 재개 순서 및 정상·임시 운영의 허용기준을 결정한다. 업무·시스템 소유자와 복원 상태를 확인하고 보완조치·모니터링을 적용한다.', 'NIST Organizational Profile의 적용 범위에 포함된 중단 시 조직의 핵심 목표에 영향을 주는 업무·정보시스템·서비스와 의존 자원에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '업무연속성/재해복구 책임자', '경영진, 업무부서, IT 운영, 정보보호, 시설, 공급자, 홍보·고객지원', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 업무영향분석을 바탕으로 복구목표·우선순위·절차·연락체계를 정하고 정기 시험과 결과 개선을 수행한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 자연재해, 통신·전력 장애, 해킹 등 조직의 핵심 서비스 및 시스템의 운영 연속성을 위협할 수 있는 재해 유형을 식별하고, 유형별 예상 피해규모 및 영향을 분석하여야 한다. 또한 복구 목표시간, 복구 목표시점을 정의하고 복구 전략 및 대책, 비상시 복구 조직, 비상연락체계, 복구 절차 등 재해 복구체계를 구축하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 조직의 핵심 서비스(업무) 연속성을 위협할 수 있는 IT 재해 유형을 식별하고, 유형별 피해규모 및 업무에 미치는 영향을 분석하여 핵심 IT 서비스(업무) 및 시스템을 식별하고 있는가?
  2) 핵심 IT 서비스 및 시스템의 중요도 및 특성에 따른 복구 목표시간, 복구 목표시점을 정의하고 있는가?
  3) 재해·재난 발생 시에도 핵심 서비스 및 시스템의 연속성을 보장할 수 있도록 복구 전략 및 대책, 비상시 복구 조직, 비상연락체계, 복구 절차 등 재해 복구 계획을 수립· 이행하고 있는가?
  4) 핵심 업무와 잔여 위험을 반영한 안전하고 지속 가능한 사고 후 운영 상태 수립의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', 'BIA, BCP/DR 계획, RTO·RPO, 비상연락망, 백업·복구 기록, 훈련·복구시험 결과 및 개선조치. ISMS-P 2.12.1 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.12.1']::text[], ARRAY['RC.RP-04']::text[], '현행 ISMS-P 매핑은 사고 후 정상·임시 운영의 허용기준과 잔여 위험 수용·보완조치를 직접 요구하지 않는다.', NULL, 'a7658677fd9c5e8d51caba293f3dcfc43bc275a96069776da1d59b13889ff6b8') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000034', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000034' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000192', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000034' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000035', '050000000001', 'CON-E-01', 'enhancement', '복구 진행상황의 지속적 전달', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000035', '0.1', 'Continuity', '대내외 관계자에게 복구목표·진행상황·잔여조치가 적시에 공유되어 대응과 복구가 일관되게 조율된다.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: 복구 진행상황의 지속적 전달. 복구 진행 중 정기 업데이트 주기, 전달 대상(내부/외부), 보고 양식과 책임자를 정의한다.', 'NIST Organizational Profile의 적용 범위에 포함된 중단 시 조직의 핵심 목표에 영향을 주는 업무·정보시스템·서비스와 의존 자원에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '업무연속성/재해복구 책임자', '경영진, 업무부서, IT 운영, 정보보호, 시설, 공급자, 홍보·고객지원', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 복구 진행 중 정기 업데이트 주기, 전달 대상(내부/외부), 보고 양식과 책임자를 정의한다. 3) 업무영향분석을 바탕으로 복구목표·우선순위·절차·연락체계를 정하고 정기 시험과 결과 개선을 수행한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 복구 진행상황의 지속적 전달 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(복구 진행 중 정기 업데이트 주기, 전달 대상(내부/외부), 보고 양식과 책임자를 정의한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?', 'BIA, BCP/DR 계획, RTO·RPO, 비상연락망, 백업·복구 기록, 훈련·복구시험 결과 및 개선조치. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['2.11.1', '2.11.5', '2.12.1']::text[], ARRAY['RC.CO-03']::text[], '2.11.5가 사고 발생 시 통지·신고·원인분석 공유를 다루어 커뮤니케이션 실행 단계 일부는 채워지지만(Partial), 복구가 진행되는 동안 내부·외부 이해관계자에게 진행상황을 정기적·지속적으로 전달하는 것 자체를 목적으로 하는 통제는 없다.', 'RC.CO-03 - 복구 활동과 운영 역량의 복원 진행 상황을 지정된 내부·외부 이해관계자에게 지속적으로 전달해야 한다.', '1c553a62d77a7e1643da5b5565e82ce85003bc590343a1546c95771157f74ddc') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000029', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000035' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000035' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000034', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000035' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000187', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000035' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000036', '050000000001', 'CON-E-02', 'enhancement', '복원자산 무결성 검증 및 정상운영 상태 확인', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000036', '0.1', 'Continuity', '복원 자산의 무결성과 정상 운영 상태가 검증되고, 백업·장애·복구체계의 개선을 통해 안전한 서비스 재개와 지속적인 가용성이 확보된다.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: 복구 과정 세부 통제. 복원 자산 무결성, 기능·성능, 서비스 정상상태, 종료 승인과 문서화를 별도 절차로 운영한다.', 'NIST Organizational Profile의 적용 범위에 포함된 중단 시 조직의 핵심 목표에 영향을 주는 업무·정보시스템·서비스와 의존 자원에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '업무연속성/재해복구 책임자', '경영진, 업무부서, IT 운영, 정보보호, 시설, 공급자, 홍보·고객지원', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 복원 자산 무결성, 기능·성능, 서비스 정상상태, 종료 승인과 문서화를 별도 절차로 운영한다. 3) 업무영향분석을 바탕으로 복구목표·우선순위·절차·연락체계를 정하고 정기 시험과 결과 개선을 수행한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 복구 과정 세부 통제 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(복원 자산 무결성, 기능·성능, 서비스 정상상태, 종료 승인과 문서화를 별도 절차로 운영한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?', 'BIA, BCP/DR 계획, RTO·RPO, 비상연락망, 백업·복구 기록, 훈련·복구시험 결과 및 개선조치. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['2.9.2', '2.9.3', '2.12.2']::text[], ARRAY['RC.RP-05']::text[], 'RC.RP-03과 RC.RP-05에 유사한 ISMS-P 항목이 매핑되어 실제 사고 후 복원 자산 검증 통제가 부족하다.', 'RC.RP-05 - 복원된 자산의 무결성을 검증하고 시스템과 서비스를 복구한 뒤 정상 운영 상태를 확인해야 한다.', '57a715ca2a75f0e3679d61cd31dc57361cebb0e47fa5b4f448f99d134ffa0cc2') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000075', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000036' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000076', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000036' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000035', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000036' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000193', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000036' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000037', '050000000001', 'CON-E-03', 'enhancement', '복구 종료 기준', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000037', '0.1', 'Continuity', '객관적인 복구 종료기준과 완결된 사고 기록을 통해 대응·통지·잔여조치의 누락을 방지하고 재발방지의 책임성을 확보한다.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: 복구 종료 기준. 복구 종료 기준, 승인권자, 잔여업무 처리, 종료 선언과 문서 완결 요건을 정의한다.', 'NIST Organizational Profile의 적용 범위에 포함된 중단 시 조직의 핵심 목표에 영향을 주는 업무·정보시스템·서비스와 의존 자원에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '업무연속성/재해복구 책임자', '경영진, 업무부서, IT 운영, 정보보호, 시설, 공급자, 홍보·고객지원', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 복구 종료 기준, 승인권자, 잔여업무 처리, 종료 선언과 문서 완결 요건을 정의한다. 3) 업무영향분석을 바탕으로 복구목표·우선순위·절차·연락체계를 정하고 정기 시험과 결과 개선을 수행한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 복구 종료 기준 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(복구 종료 기준, 승인권자, 잔여업무 처리, 종료 선언과 문서 완결 요건을 정의한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?', 'BIA, BCP/DR 계획, RTO·RPO, 비상연락망, 백업·복구 기록, 훈련·복구시험 결과 및 개선조치. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['2.11.5']::text[], ARRAY['RC.RP-06']::text[], '사고 복구 완료의 종료 기준과 공식 선언에 대한 내용이 ISMS-P에 없다.', 'RC.RP-06 - 정의된 종료 기준에 따라 사고 복구 완료를 공식 선언하고 관련 기록과 문서를 완결해야 한다.', 'a54aa965085a158b1ab465dbbd8c2d67000f9f1548a906dcda81113c36a1c76d') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000037' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000194', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000037' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000038', '050000000001', 'HRS-C-01', 'common', '인사 전 주기에 사이버보안 통합', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000038', '0.1', 'Human resource security', '인사 전 주기에 주요 직무자의 보안 책임과 비밀유지 의무를 명확히 하여 권한 잔존·자산 미반납·의무 위반 위험을 줄인다.', '조직은 다음을 운영 목표로 정한다: 인사 전 주기에 사이버보안 통합. 이를 위해 2.2.1 주요 직무자 지정 및 관리, 2.2.3 보안 서약, 2.2.5 퇴직 및 직무변경 관리, 2.2.6 보안 위반 시 조치에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 GV.RR-04 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 임직원·계약직·파견자 등 조직 정보와 시스템에 접근하거나 보안 책임을 수행하는 인력에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '인사부서 / 정보보호 담당부서', '각 부서장, 법무, 교육담당, IT 운영, 개인정보보호, 외주관리', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 입사·재직·직무변경·퇴직 전 과정에 보안 책임, 직무분리, 서약, 교육, 권한 회수 절차를 연계한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 개인정보 및 중요정보의 취급이나 주요 시스템 접근 등 주요 직무의 기준과 관리방안을 수립하고, 주요 직무자를 최소한으로 지정하여 그 목록을 최신으로 관리하여야 한다. / 정보자산을 취급하거나 접근권한이 부여된 임직원·임시직원·외부자 등이 내부 정책 및 관련 법규, 비밀유지 의무 등 준수사항을 명확히 인지할 수 있도록 업무 특성에 따른 정보보호 서약을 받아야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 개인정보 및 중요정보의 취급, 주요 시스템 접근 등 주요 직무의 기준을 명확히 정의하고 있는가?
  2) 주요 직무를 수행하는 임직원 및 외부자를 주요 직무자로 지정하고 그 목록을 최신으로 관리하고 있는가?
  3) 업무상 개인정보를 취급하는 자를 개인정보취급자로 지정하고 목록을 최신으로 관리하고 있는가?
  4) 인사 전 주기에 사이버보안 통합의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '직무기술서, 보안서약서, 주요직무자 명부, 교육계획·이수기록, 인사변경·권한회수 기록, 징계 절차. ISMS-P 2.2.1, 2.2.3, 2.2.5, 2.2.6 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.2.1', '2.2.3', '2.2.5', '2.2.6']::text[], ARRAY['GV.RR-04']::text[], NULL, NULL, 'bec1411b68d04e6c2acee217273cc79f2fe13ba10f2b4545d35cf82f8a5d755a') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000036', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000038' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000038', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000038' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000040', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000038' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000041', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000038' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000133', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000038' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000039', '050000000001', 'HRS-C-02', 'common', '전사 인력의 기본 사이버보안 인식과 안전한 업무 수행 역량 확보', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000039', '0.1', 'Human resource security', '모든 인력이 보안·개인정보보호 의무와 위협을 이해하고 안전하게 업무를 수행하도록 기본 인식과 역할별 역량을 지속적으로 확보한다.', '조직은 다음을 운영 목표로 정한다: 전사 인력의 기본 사이버보안 인식과 안전한 업무 수행 역량 확보. 이를 위해 2.2.4 인식제고 및 교육훈련에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 PR.AT-01 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 임직원·계약직·파견자 등 조직 정보와 시스템에 접근하거나 보안 책임을 수행하는 인력에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '인사부서 / 정보보호 담당부서', '각 부서장, 법무, 교육담당, IT 운영, 개인정보보호, 외주관리', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 입사·재직·직무변경·퇴직 전 과정에 보안 책임, 직무분리, 서약, 교육, 권한 회수 절차를 연계한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 임직원 및 관련 외부자가 조직의 관리체계와 정책을 이해하고 직무별 전문성을 확보할 수 있도록 연간 인식제고 활동 및 교육훈련 계획을 수립·운영하고, 그 결과에 따른 효과성을 평가하여 다음 계획에 반영하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보보호 및 개인정보보호 교육의 시기, 기간, 대상, 내용, 방법 등의 내용이 포함된 연간 교육 계획을 수립하고 경영진의 승인을 받고 있는가?
  2) 관리체계 범위 내 모든 임직원과 외부자를 대상으로 연간 교육 계획에 따라 연 1회 이상 정기적으로 교육을 수행하고? 3) 전사 인력의 기본 사이버보안 인식과 안전한 업무 수행 역량 확보의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '직무기술서, 보안서약서, 주요직무자 명부, 교육계획·이수기록, 인사변경·권한회수 기록, 징계 절차. ISMS-P 2.2.4 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.2.4']::text[], ARRAY['PR.AT-01']::text[], NULL, NULL, 'd38bdf5d19becad288dabc7fbfab23bc564b3257b37881cfaaa5d4586a98d01c') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000039', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000039' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000171', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000039' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000040', '050000000001', 'HRS-C-03', 'common', '전문 역할별 사이버보안 지식과 직무 수행 역량 확보', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000040', '0.1', 'Human resource security', '전사 기본교육과 연계된 전문 역할별 교육을 통해 보안·개인정보보호 업무 수행에 필요한 지식·기술·숙련도를 확보한다.', '조직은 다음을 운영 목표로 정한다: 전문 역할별 사이버보안 지식과 직무 수행 역량 확보. 이를 위해 2.2.4 인식제고 및 교육훈련에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 PR.AT-02 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 임직원·계약직·파견자 등 조직 정보와 시스템에 접근하거나 보안 책임을 수행하는 인력에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '인사부서 / 정보보호 담당부서', '각 부서장, 법무, 교육담당, IT 운영, 개인정보보호, 외주관리', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 입사·재직·직무변경·퇴직 전 과정에 보안 책임, 직무분리, 서약, 교육, 권한 회수 절차를 연계한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 임직원 및 관련 외부자가 조직의 관리체계와 정책을 이해하고 직무별 전문성을 확보할 수 있도록 연간 인식제고 활동 및 교육훈련 계획을 수립·운영하고, 그 결과에 따른 효과성을 평가하여 다음 계획에 반영하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보보호 및 개인정보보호 교육의 시기, 기간, 대상, 내용, 방법 등의 내용이 포함된 연간 교육 계획을 수립하고 경영진의 승인을 받고 있는가?
  2) 관리체계 범위 내 모든 임직원과 외부자를 대상으로 연간 교육 계획에 따라 연 1회 이상 정기적으로 교육을 수행하고? 3) 전문 역할별 사이버보안 지식과 직무 수행 역량 확보의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '직무기술서, 보안서약서, 주요직무자 명부, 교육계획·이수기록, 인사변경·권한회수 기록, 징계 절차. ISMS-P 2.2.4 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.2.4']::text[], ARRAY['PR.AT-02']::text[], NULL, NULL, '123b3161feb3b93b68718bb2f4e202dfc5865ce94d0b5957867786fd28c6af3f') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000039', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000040' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000172', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000040' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000041', '050000000001', 'IAM-C-01', 'common', '신원(Identity) 및 자격증명 수명주기(Credential Lifecycle) 관리', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000041', '0.1', 'Identity and access management', '사용자·서비스·장비의 신원(Identity)을 고유하게 식별하고 계정·특수권한·자격증명·암호키의 수명주기(Credential Lifecycle)를 관리하여 비인가 사용과 책임추적 공백을 방지한다.', '조직은 신원(Identity) 및 자격증명 수명주기(Credential Lifecycle)를 체계적으로 관리해야 한다. 이를 위해 2.5.1 사용자 계정 관리, 2.5.2 사용자 식별, 2.5.4 비밀번호 관리, 2.5.5 특수 계정 및 권한 관리, 2.7.2 암호키 관리에 관한 정책·절차·기술적 조치를 수립·이행하고 책임자·주기·승인·예외 기준과 기록을 관리한다.', 'NIST Organizational Profile의 적용 범위에 포함된 사용자·관리자·서비스 계정 및 조직 정보·시스템·응용프로그램에 대한 논리적 접근에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', 'IAM/IT 운영 책임자', '정보보호, 인사, 시스템·응용프로그램 소유자, 개인정보보호, 내부감사', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 신원확인, 계정 발급, 인증, 권한 승인·변경·회수, 정기 검토와 특권계정 모니터링을 일관된 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보시스템과 개인정보 및 중요정보에 대한 비인가 접근을 통제하고 업무 목적에 따른 접근권한을 최소한으로 부여할 수 있도록 사용자 등록·해지 및 접근권한 부여·변경·말소 절차를 수립·이행하고, 사용자 등록 및 권한부여 시 사용자에게 보안책임이 있음을 규정화하고 인식시켜야 한다. / 사용자 계정은 사용자별로 유일하게 구분할 수 있도록 식별자를 할당하고 추측 가능한 식별자 사용을 제한하여야 하며, 동일한 식별자를 공유하여 사용하는 경우 그 사유와 타당성을 검토하여 책임자의 승인 및 책임추적성 확보 등 보완대책을 수립·이행하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 사용자·서비스·장비의 신원을 고유하게 식별하고 계정의 생성·변경·삭제 절차를 운영하는가?
  2) 계정·특수권한·자격증명·암호키의 발급·변경·회수·폐기 수명주기를 관리하는가?
  3) 최소권한 원칙과 정기 검토를 통해 비인가 사용을 방지하는가?
  4) 신원과 자격증명의 사용 주체 및 변경 이력을 추적할 수 있는가?', '계정·권한 목록, 신청·승인 기록, 인증정책·설정, 특권계정 사용로그, 접근권한 검토·회수 결과. ISMS-P 2.5.1, 2.5.2, 2.5.4, 2.5.5, 2.7.2 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.5.1', '2.5.2', '2.5.4', '2.5.5', '2.7.2']::text[], ARRAY['PR.AA-01']::text[], NULL, NULL, 'aa19ea25d3d3c996ccbd6dcacc3924bcbb538a0b6beca293258a5f16e025a3a7') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000053', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000041' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000054', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000041' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000056', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000041' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000057', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000041' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000067', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000041' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000165', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000041' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000042', '050000000001', 'IAM-C-02', 'common', '사용자·서비스·장비의 Identity 검증을 통한 비인가 접근 방지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000042', '0.1', 'Identity and access management', '사용자·서비스·장비의 신뢰할 수 있는 인증과 안전한 네트워크·시스템 접근을 통해 비인가 접속과 자격증명 오남용을 방지한다.', '조직은 다음을 운영 목표로 정한다: 사용자·서비스·장비의 Identity 검증을 통한 비인가 접근 방지. 이를 위해 2.5.3 사용자 인증, 2.6.1 네트워크 접근, 2.6.2 정보시스템 접근, 2.5.4 비밀번호 관리에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 PR.AA-03 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 사용자·관리자·서비스 계정 및 조직 정보·시스템·응용프로그램에 대한 논리적 접근에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', 'IAM/IT 운영 책임자', '정보보호, 인사, 시스템·응용프로그램 소유자, 개인정보보호, 내부감사', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 신원확인, 계정 발급, 인증, 권한 승인·변경·회수, 정기 검토와 특권계정 모니터링을 일관된 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보시스템과 개인정보 및 중요정보에 대한 사용자의 접근은 안전한 인증절차와 필요에 따라 강화된 인증방식을 적용하여야 한다. 또한 로그인 횟수 제한, 불법 로그인 시도 경고 등 비인가자 접근 통제방안을 수립·이행하여야 한다. / 네트워크에 대한 비인가 접근을 통제하기 위하여 IP관리, 단말인증 등 관리절차를 수립· 이행하고, 업무목적 및 중요도에 따라 네트워크 분리(DMZ, 서버팜, DB존, 개발존 등)와 접근통제를 적용하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보시스템 및 개인정보처리시스템에 대한 접근은 사용자 인증, 로그인 횟수 제한, 불법 로그인 시도 경고 등 안전한 사용자 인증 절차에 따라 통제하고 있는가?
  2) 정보통신망을 통하여 외부에서 개인정보처리시스템에 접속하려는 경우에는 법적 요구사항에 따라 안전한 인증수단 또는 안전한 접속수단을 적용하고 있는가?
  3) 조직의 네트워크에 접근할 수 있는 모든 경로를 식별하고 접근통제 정책에 따라 내부 네트워크는 인가된 사용자만이 접근할 수 있도록 통제하고 있는가?
  4) 사용자·서비스·장비의 Identity 검증을 통한 비인가 접근 방지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '계정·권한 목록, 신청·승인 기록, 인증정책·설정, 특권계정 사용로그, 접근권한 검토·회수 결과. ISMS-P 2.5.3, 2.6.1, 2.6.2, 2.5.4 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.5.3', '2.6.1', '2.6.2', '2.5.4']::text[], ARRAY['PR.AA-03']::text[], NULL, NULL, '6de97dec510d956f39a77b2b39c3077ba018fdfb1b77b8bfffed69f3544162cb') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000055', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000042' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000059', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000042' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000060', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000042' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000056', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000042' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000167', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000042' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000043', '050000000001', 'IAM-C-03', 'common', '정책 기반 권한 Lifecycle 관리와 최소 권한·직무 분리의 보장', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000043', '0.1', 'Identity and access management', '직무와 업무 필요성에 맞는 최소권한·직무분리를 유지하고 인사변경과 정기 검토를 통해 권한·자산의 잔존과 오남용을 방지한다.', '조직은 다음을 운영 목표로 정한다: 정책 기반 권한 Lifecycle 관리와 최소 권한·직무 분리의 보장. 이를 위해 2.5.1 사용자 계정 관리, 2.5.5 특수 계정 및 권한 관리, 2.5.6 접근권한 검토, 2.6.2 정보시스템 접근, 2.6.3 응용프로그램 접근, 2.6.4 데이터베이스 접근, 2.2.2 직무 분리, 2.2.5 퇴직 및 직무변경 관리에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 PR.AA-05 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 사용자·관리자·서비스 계정 및 조직 정보·시스템·응용프로그램에 대한 논리적 접근에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', 'IAM/IT 운영 책임자', '정보보호, 인사, 시스템·응용프로그램 소유자, 개인정보보호, 내부감사', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 신원확인, 계정 발급, 인증, 권한 승인·변경·회수, 정기 검토와 특권계정 모니터링을 일관된 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보시스템과 개인정보 및 중요정보에 대한 비인가 접근을 통제하고 업무 목적에 따른 접근권한을 최소한으로 부여할 수 있도록 사용자 등록·해지 및 접근권한 부여·변경·말소 절차를 수립·이행하고, 사용자 등록 및 권한부여 시 사용자에게 보안책임이 있음을 규정화하고 인식시켜야 한다. / 정보시스템 관리, 개인정보 및 중요정보 관리 등 특수 목적을 위하여 사용하는 계정 및 권한은 최소한으로 부여하고 별도로 식별하여 통제하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보시스템과 개인정보 및 중요정보에 접근할 수 있는 사용자 계정 및 접근권한의 등록·변경·삭제에 관한 공식적인 절차를 수립·이행하고 있는가?
  2) 정보시스템과 개인정보 및 중요정보에 접근할 수 있는 사용자 계정 및 접근권한 생성· 등록·변경 시 직무별 접근권한 분류 체계에 따라 업무상 필요한 최소한의 권한만을 부여하고 있는가?
  3) 사용자에게 계정 및 접근권한을 부여하는 경우 해당 계정에 대한 보안책임이 본인에게 있음을 명확히 인식시키고 있는가?
  4) 정책 기반 권한 Lifecycle 관리와 최소 권한·직무 분리의 보장의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '계정·권한 목록, 신청·승인 기록, 인증정책·설정, 특권계정 사용로그, 접근권한 검토·회수 결과. ISMS-P 2.5.1, 2.5.5, 2.5.6, 2.6.2, 2.6.3, 2.6.4, 2.2.2, 2.2.5 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.5.1', '2.5.5', '2.5.6', '2.6.2', '2.6.3', '2.6.4', '2.2.2', '2.2.5']::text[], ARRAY['PR.AA-05']::text[], NULL, NULL, 'a8f62179d32b146ef66246fa709efe17960cff164f3cb27e5406f1b76c853f50') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000053', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000043' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000057', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000043' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000058', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000043' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000060', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000043' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000061', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000043' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000062', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000043' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000037', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000043' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000040', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000043' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000169', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000043' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000044', '050000000001', 'IAM-E-01', 'enhancement', '신원 확인·Credential Binding', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000044', '0.1', 'Identity and access management', '확인된 신원과 고유 자격증명을 신뢰성 있게 연결하고 안전하게 인증하여 명의도용·공유계정 오남용과 비인가 접근을 방지한다.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: 신원 확인·Credential Binding. 위험수준별 신원확인 기준(대면/비대면 신원증빙 등)과 신원-credential 연결(binding) 절차를 정의한다.', 'NIST Organizational Profile의 적용 범위에 포함된 사용자·관리자·서비스 계정 및 조직 정보·시스템·응용프로그램에 대한 논리적 접근에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', 'IAM/IT 운영 책임자', '정보보호, 인사, 시스템·응용프로그램 소유자, 개인정보보호, 내부감사', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 위험수준별 신원확인 기준(대면/비대면 신원증빙 등)과 신원-credential 연결(binding) 절차를 정의한다. 3) 신원확인, 계정 발급, 인증, 권한 승인·변경·회수, 정기 검토와 특권계정 모니터링을 일관된 절차로 운영한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 신원 확인·Credential Binding 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(위험수준별 신원확인 기준(대면/비대면 신원증빙 등)과 신원-credential 연결(binding) 절차를 정의한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?
  4) 위험 수준별 신원확인 방법과 신원-자격증명의 연결·변경·복구 승인 절차가 정의·이행되는가?', '계정·권한 목록, 신청·승인 기록, 인증정책·설정, 특권계정 사용로그, 접근권한 검토·회수 결과. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['2.5.2', '2.5.3']::text[], ARRAY['PR.AA-02']::text[], '계정 식별자 부여(2.5.2)와 로그인 인증(2.5.3)은 있으나, 상호작용 맥락과 위험수준에 따라 신원을 확인하고 검증된 신원을 credential에 연결하는 identity proofing 절차는 명시되어 있지 않다.', 'PR.AA-02 - 상호작용의 맥락과 위험에 맞게 Identity를 확인하고 검증된 Identity를 Credential에 연결해야 한다.', 'c72eaef35a50a1156b346ddb704b5730acdb9b9525ffe02a505dcbf908d4642d') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000054', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000044' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000055', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000044' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000166', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000044' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000045', '050000000001', 'IAM-E-02', 'enhancement', 'Identity Assertion 보호·전달·검증', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000045', '0.1', 'Identity and access management', '신원 주장 정보의 진위·무결성과 안전한 전달·인증을 보장하여 위조·재사용과 비인가 접근을 방지한다.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: Identity Assertion 보호·전달·검증. assertion 서명·암호화, 유효기간·재사용 방지, 발급자 신뢰관계 검증 기준을 수립한다.', 'NIST Organizational Profile의 적용 범위에 포함된 사용자·관리자·서비스 계정 및 조직 정보·시스템·응용프로그램에 대한 논리적 접근에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', 'IAM/IT 운영 책임자', '정보보호, 인사, 시스템·응용프로그램 소유자, 개인정보보호, 내부감사', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) assertion 서명·암호화, 유효기간·재사용 방지, 발급자 신뢰관계 검증 기준을 수립한다. 3) 신원확인, 계정 발급, 인증, 권한 승인·변경·회수, 정기 검토와 특권계정 모니터링을 일관된 절차로 운영한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) Identity Assertion 보호·전달·검증 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(assertion 서명·암호화, 유효기간·재사용 방지, 발급자 신뢰관계 검증 기준을 수립한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?', '계정·권한 목록, 신청·승인 기록, 인증정책·설정, 특권계정 사용로그, 접근권한 검토·회수 결과. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['2.5.3']::text[], ARRAY['PR.AA-04']::text[], '사용자 로그인 인증(2.5.3)만 있고, SAML/OIDC 등 identity assertion의 생성·전달 보호와 수신측의 유효성·신뢰관계 검증에 대응하는 기준이 없다.', 'PR.AA-04 - Identity Assertion을 안전하게 보호·전달하고 수신 시 유효성과 신뢰성을 검증해야 한다.', 'ea3265a397560fa57f2b8b61ba5df7722d27015736e8bc22db877c630b3a5355') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000055', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000045' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000168', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000045' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000046', '050000000001', 'IAM-L-01', 'local', '이용자 단말기 접근 보호', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000046', '0.1', 'Identity and access management', '이용자가 단말 정보·기능의 접근 목적과 필요성을 이해하고 동의·철회 선택권을 실질적으로 통제할 수 있다.', '정보주체(이용자)의 이동통신단말장치 내에 저장되어 있는 정보 및 이동통신단말장치에 설치된 기능에 접근이 필요한 경우 이를 명확하게 인지할 수 있도록 알리고 정보주체 (이용자)의 동의를 받아야 한다.', '모바일 앱 등이 이용자 단말의 정보 또는 카메라·위치·연락처 등 기능에 접근하는 경우에 적용한다. 해당하지 않는 경우 개인정보 처리현황과 법적 검토를 근거로 비적용 사유 및 승인자를 기록한다.', '개인정보보호책임자(CPO) / 개인정보보호 담당부서', '모바일 개발, 서비스 기획, 정보보호, 법무, QA', '1) 개인정보 처리현황과 법적 근거를 식별한다. 2) 다음 인증기준을 정책·업무절차·시스템에 반영한다: 정보주체(이용자)의 이동통신단말장치 내에 저장되어 있는 정보 및 이동통신단말장치에 설치된 기능에 접근이 필요한 경우 이를 명확하게 인지할 수 있도록 알리고 정보주체 (이용자)의 동의를 받아야 한다. 3) 설계·운영 시 다음 확인사항을 검토한다: 정보주체(이용자)의 이동통신단말장치 내에 저장되어 있는 정보 및 이동통신단말장치에 설치된 기능에 대하여 접근할 수 있는 권한이 필요한 경우 명확하게 인지할 수 있도록 알리고 정보주체(이용자)의 동의를 받고 있는가? / 이동통신단말장치 내에서 해당 서비스를 제공하기 위하여 반드시 필요한 접근권한이 아닌 경우, 정보주체(이용자)가 동의하지 않아도 서비스 제공을 거부하지 않도록 하고 있는가? 4) 동의·통지·처리·제공·파기 등 이행 기록을 보관하고 법령·서비스 변경 시 재검토한다.', '1) 정보주체(이용자)의 이동통신단말장치 내에 저장되어 있는 정보 및 이동통신단말장치에 설치된 기능에 대하여 접근할 수 있는 권한이 필요한 경우 명확하게 인지할 수 있도록 알리고 정보주체(이용자)의 동의를 받고 있는가?
  2) 이동통신단말장치 내에서 해당 서비스를 제공하기 위하여 반드시 필요한 접근권한이 아닌 경우, 정보주체(이용자)가 동의하지 않아도 서비스 제공을 거부하지 않도록 하고 있는가?
  3) 이동통신단말장치 내에서 해당 접근권한에 대한 정보주체(이용자)의 동의 및 철회방법을 마련하고 있는가?', '권한 목록·필수성 검토, 접근권한 고지·동의 화면, 거부 시 기능 시험, 철회 방법·로그, 앱 심사자료', ARRAY['3.2.3']::text[], ARRAY[]::text[], NULL, NULL, '1e78873a4adc3086589ced57c703e6c62c8b621243b96c9b28fc4dc7311e4de4') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000090', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000046' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000047', '050000000001', 'INF-C-01', 'common', '저장 데이터의 기밀성·무결성·가용성 보장', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000047', '0.1', 'Information protection', '저장 데이터의 기밀성·무결성·가용성을 확보하고 암호키·업무환경·출력물·보조매체의 취약점으로 인한 정보 유출과 손실을 방지한다.', '조직은 다음을 운영 목표로 정한다: Data-at-Rest의 기밀성·무결성·가용성 보장. 이를 위해 2.7.1 암호정책 적용, 2.7.2 암호키 관리, 2.4.7 업무환경 보안, 2.10.7 보조저장매체 관리에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 PR.DS-01 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 수집·저장·이용·전송·공유·보관·파기되는 중요정보 및 개인정보에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '정보보호 담당부서 / 개인정보보호책임자(CPO)', '데이터 소유자, 업무부서, IT 운영, 개발, 법무·컴플라이언스, 공급자 관리', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 정보의 중요도와 처리단계에 따라 최소수집, 분류, 암호화, 무결성·가용성, 보존·파기 및 개인정보 보호조치를 적용한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 개인정보 및 주요정보 보호를 위하여 법적 요구사항을 반영한 암호화 대상, 암호 강도, 암호 사용 정책을 수립하고 개인정보 및 주요정보의 저장·전송·전달 시 암호화를 적용하여야 한다. / 암호키의 안전한 생성·이용·보관·배포·파기를 위한 관리 절차를 수립·이행하고, 필요 시 복구방안을 마련하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 개인정보 및 주요정보의 보호를 위하여 법적 요구사항을 반영한 암호화 대상, 암호강도, 암호사용 등이 포함된 암호정책을 수립하고 있는가?
  2) 암호정책에 따라 개인정보 및 주요정보의 저장, 전송, 전달 시 암호화를 수행하고 있는가?
  3) 암호키 생성, 이용, 보관, 배포, 변경, 복구, 파기 등에 관한 절차를 수립·이행하고 있는가?
  4) Data-at-Rest의 기밀성·무결성·가용성 보장의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '정보분류·처리 기준, 암호화 설정·키관리 기록, 데이터 처리·제공대장, 보존기간표, 파기·분리보관 기록. ISMS-P 2.7.1, 2.7.2, 2.4.7, 2.10.7 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.7.1', '2.7.2', '2.4.7', '2.10.7']::text[], ARRAY['PR.DS-01']::text[], NULL, NULL, '5176303efe469b6a633fb801837bd991643fe32b2f77b5fe97c8e25af84f1232') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000066', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000047' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000067', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000047' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000052', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000047' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000026', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000047' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000173', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000047' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000048', '050000000001', 'INF-E-01', 'enhancement', '전송 데이터 기밀성·무결성·가용성', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000048', '0.1', 'Information protection', '조직 내외의 정보전송과 전자거래에서 암호·키관리 및 안전한 연계를 통해 데이터의 기밀성·무결성·가용성을 보장한다.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: 전송 데이터 무결성·가용성. MAC·전자서명 등 무결성 검증과 전송 서비스 이중화·RTO 기준을 보완한다.', 'NIST Organizational Profile의 적용 범위에 포함된 수집·저장·이용·전송·공유·보관·파기되는 중요정보 및 개인정보에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '정보보호 담당부서 / 개인정보보호책임자(CPO)', '데이터 소유자, 업무부서, IT 운영, 개발, 법무·컴플라이언스, 공급자 관리', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) MAC·전자서명 등 무결성 검증과 전송 서비스 이중화·RTO 기준을 보완한다. 3) 정보의 중요도와 처리단계에 따라 최소수집, 분류, 암호화, 무결성·가용성, 보존·파기 및 개인정보 보호조치를 적용한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 전송 데이터 무결성·가용성 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(MAC·전자서명 등 무결성 검증과 전송 서비스 이중화·RTO 기준을 보완한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?', '정보분류·처리 기준, 암호화 설정·키관리 기록, 데이터 처리·제공대장, 보존기간표, 파기·분리보관 기록. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['2.10.4', '2.10.5', '2.7.1', '2.7.2']::text[], ARRAY['PR.DS-02']::text[], '2.7.1은 암호화 기반 기밀성만 다루고, 2.10.5는 전송 절차·채널 보호에 초점이라 무결성 검증과 전송 서비스 가용성을 다루는 통제가 없다.', 'PR.DS-02 - 전송 데이터의 기밀성·무결성·가용성 보장', '3ce15a794db502e24e124315ba86079210e5b30987abcddd5f53532e266602d7') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000023', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000048' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000024', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000048' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000066', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000048' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000067', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000048' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000174', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000048' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000049', '050000000001', 'INF-E-02', 'enhancement', 'Data-in-Use 보호', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000049', '0.1', 'Information protection', '사용 중 데이터의 기밀성·무결성·가용성과 개인정보의 정확성·최신성을 보장하고, 접근·노출 최소화와 안전한 가명·익명처리로 재식별과 부적절한 이용을 방지한다.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: Data-in-Use 보호. 메모리 보호, confidential computing, 실행 중 암호화·무결성·가용성 통제를 추가한다.', 'NIST Organizational Profile의 적용 범위에 포함되고 개인정보를 처리하는 수집·저장·이용·전송·공유·보관·파기되는 중요정보 및 개인정보에 적용한다. 비적용 시 처리현황·법적 근거·위험평가와 승인자를 기록한다.', '정보보호 담당부서 / 개인정보보호책임자(CPO)', '데이터 소유자, 업무부서, IT 운영, 개발, 법무·컴플라이언스, 공급자 관리', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 메모리 보호, confidential computing, 실행 중 암호화·무결성·가용성 통제를 추가한다. 3) 정보의 중요도와 처리단계에 따라 최소수집, 분류, 암호화, 무결성·가용성, 보존·파기 및 개인정보 보호조치를 적용한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) Data-in-Use 보호 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(메모리 보호, confidential computing, 실행 중 암호화·무결성·가용성 통제를 추가한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?', '정보분류·처리 기준, 암호화 설정·키관리 기록, 데이터 처리·제공대장, 보존기간표, 파기·분리보관 기록. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['2.6.3', '2.6.4', '3.2.2', '3.2.5']::text[], ARRAY['PR.DS-10']::text[], 'ISMS-P에는 가용성과 실행 중 데이터 보호 전체를 포괄하는 통제사항이 명시되어 있지 않다.', 'PR.DS-10 - 처리·조회·연산 등 사용 중인 데이터의 기밀성·무결성·가용성을 보호해야 한다.', '4b0e98b4d51dd4b5e45a9c80358c2e0af1f2a752bf6755a67f45821770be4803') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000061', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000049' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000062', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000049' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000089', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000049' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000092', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000049' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000175', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000049' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000050', '050000000001', 'INF-L-01', 'local', '개인정보 수집 제한', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000050', '0.1', 'Information protection', '목적에 필요한 최소정보만 수집하여 과도한 개인정보 처리를 방지하고 선택정보에 대한 정보주체의 동의 거부권을 보장한다.', '개인정보를 수집하는 경우 처리 목적에 필요한 최소한의 개인정보만을 수집하여야 하며, 정보주체가 선택적으로 동의할 수 있는 사항 등에 동의하지 아니한다는 이유로 정보주체에게 재화 또는 서비스의 제공을 거부하지 않아야 한다.', '개인정보를 수집하는 모든 업무·서비스에 적용한다. 해당하지 않는 경우 개인정보 처리현황과 법적 검토를 근거로 비적용 사유 및 승인자를 기록한다.', '개인정보보호책임자(CPO) / 개인정보보호 담당부서', '서비스 기획, 업무부서, 법무, 개발, 개인정보보호', '1) 개인정보 처리현황과 법적 근거를 식별한다. 2) 다음 인증기준을 정책·업무절차·시스템에 반영한다: 개인정보를 수집하는 경우 처리 목적에 필요한 최소한의 개인정보만을 수집하여야 하며, 정보주체가 선택적으로 동의할 수 있는 사항 등에 동의하지 아니한다는 이유로 정보주체에게 재화 또는 서비스의 제공을 거부하지 않아야 한다. 3) 설계·운영 시 다음 확인사항을 검토한다: 개인정보를 수집하는 경우 그 목적에 필요한 범위에서 최소한의 정보만을 수집하고 있는가? / 정보주체의 동의를 받아 개인정보를 수집하는 경우 필요한 최소한의 정보 외의 개인정보 수집에는 동의하지 않을 수 있다는 사실을 구체적으로 알리고 있는가? 4) 동의·통지·처리·제공·파기 등 이행 기록을 보관하고 법령·서비스 변경 시 재검토한다.', '1) 개인정보를 수집하는 경우 그 목적에 필요한 범위에서 최소한의 정보만을 수집하고 있는가?
  2) 정보주체의 동의를 받아 개인정보를 수집하는 경우 필요한 최소한의 정보 외의 개인정보 수집에는 동의하지 않을 수 있다는 사실을 구체적으로 알리고 있는가?
  3) 정보주체가 수집 목적에 필요한 최소한의 정보 이외의 개인정보 수집에 동의하지 않는다는 이유로 서비스 또는 재화의 제공을 거부하지 않도록 하고 있는가?', '개인정보 항목-목적 매핑표, 최소수집 검토·승인 기록, 필수/선택 동의 화면, 거부 시 서비스 시험 결과', ARRAY['3.1.2']::text[], ARRAY[]::text[], NULL, NULL, '945b36c2b91f8948cc4a56f21044c50cc24a3554343f9b0213c81c9c2411d6e4') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000082', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000050' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000051', '050000000001', 'INF-L-02', 'local', '민감정보 및 고유식별정보의 처리 제한', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000051', '0.1', 'Information protection', '민감정보·고유식별정보의 적법한 처리와 민감정보 공개에 대한 선택권을 보장하여 사생활 침해 위험을 줄인다.', '민감정보와 고유식별정보(주민등록번호 제외)를 처리하기 위해서는 법령에서 구체적으로 처리를 요구하거나 허용하는 경우를 제외하고는 정보주체의 별도 동의를 받아야 한다.', '민감정보 또는 주민등록번호 외 고유식별정보를 처리하는 경우에 적용한다. 해당하지 않는 경우 개인정보 처리현황과 법적 검토를 근거로 비적용 사유 및 승인자를 기록한다.', '개인정보보호책임자(CPO) / 개인정보보호 담당부서', '법무, 업무부서, 서비스 기획, 개발, 정보보호', '1) 개인정보 처리현황과 법적 근거를 식별한다. 2) 다음 인증기준을 정책·업무절차·시스템에 반영한다: 민감정보와 고유식별정보(주민등록번호 제외)를 처리하기 위해서는 법령에서 구체적으로 처리를 요구하거나 허용하는 경우를 제외하고는 정보주체의 별도 동의를 받아야 한다. 3) 설계·운영 시 다음 확인사항을 검토한다: 민감정보는 정보주체로부터 별도의 동의를 받거나 관련 법령에 근거가 있는 경우에만 처리하고 있는가? / 고유식별정보(주민등록번호 제외)는 정보주체로부터 별도의 동의를 받거나 관련 법령에 구체적인 근거가 있는 경우에만 처리하고 있는가? 4) 동의·통지·처리·제공·파기 등 이행 기록을 보관하고 법령·서비스 변경 시 재검토한다.', '1) 민감정보는 정보주체로부터 별도의 동의를 받거나 관련 법령에 근거가 있는 경우에만 처리하고 있는가?
  2) 고유식별정보(주민등록번호 제외)는 정보주체로부터 별도의 동의를 받거나 관련 법령에 구체적인 근거가 있는 경우에만 처리하고 있는가?
  3) 재화 또는 서비스를 제공하는 과정에서 공개되는 정보에 정보주체의 민감정보가 포함됨으로써 사생활 침해의 위험성이 있다고 판단하는 때에는 재화 또는 서비스의 제공 전에 민감정보의 공개 가능성 및 비공개를 선택하는 방법을 정보주체가 알아보기 쉽게 알리고 있는가?', '민감·고유식별정보 목록, 별도 동의서, 법적 근거 검토, 공개 선택 안내, 암호화·접근통제 기록', ARRAY['3.1.4']::text[], ARRAY[]::text[], NULL, NULL, '1a0a18e1e1db3db90339afca1ef8733c2ed86395130b46f6e78a0e02a49b4bb1') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000084', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000051' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000052', '050000000001', 'INF-L-03', 'local', '처리목적 달성 후 개인정보 보유 시 조치', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000052', '0.1', 'Information protection', '처리목적 달성 후 보존이 필요한 개인정보의 항목·기간·접근·이용을 최소화하여 법적 의무를 충족하면서 불필요한 처리를 방지한다.', '개인정보의 보유기간 경과 또는 처리목적 달성 후에도 관련 법령 등에 따라 파기하지 않고 보존하는 경우에는 해당 목적에 필요한 최소한의 항목으로 제한하고 다른 개인정보와 분리하여 저장·관리하여야 한다.', '처리목적 달성 또는 보유기간 경과 후에도 법령에 따라 개인정보를 보존해야 하는 경우에 적용한다. 해당하지 않는 경우 개인정보 처리현황과 법적 검토를 근거로 비적용 사유 및 승인자를 기록한다.', '개인정보보호책임자(CPO) / 개인정보보호 담당부서', '데이터·DB 운영, 법무, 업무부서, 정보보호, 내부감사', '1) 개인정보 처리현황과 법적 근거를 식별한다. 2) 다음 인증기준을 정책·업무절차·시스템에 반영한다: 개인정보의 보유기간 경과 또는 처리목적 달성 후에도 관련 법령 등에 따라 파기하지 않고 보존하는 경우에는 해당 목적에 필요한 최소한의 항목으로 제한하고 다른 개인정보와 분리하여 저장·관리하여야 한다. 3) 설계·운영 시 다음 확인사항을 검토한다: 개인정보의 보유기간 경과 또는 처리목적 달성 후에도 관련 법령 등에 따라 파기하지 않고 보존하는 경우, 관련 법령에 따른 최소한의 기간으로 한정하여 최소한의 정보만을 보존하도록 관리하고 있는가? / 개인정보의 보유기간 경과 또는 처리목적 달성 후에도 관련 법령 등에 따라 파기하지 않고 보존하는 경우 해당 개인정보 또는 개인정보파일을 다른 개인정보와 분리하여 저장·관리하고 있는가? 4) 동의·통지·처리·제공·파기 등 이행 기록을 보관하고 법령·서비스 변경 시 재검토한다.', '1) 개인정보의 보유기간 경과 또는 처리목적 달성 후에도 관련 법령 등에 따라 파기하지 않고 보존하는 경우, 관련 법령에 따른 최소한의 기간으로 한정하여 최소한의 정보만을 보존하도록 관리하고 있는가?
  2) 개인정보의 보유기간 경과 또는 처리목적 달성 후에도 관련 법령 등에 따라 파기하지 않고 보존하는 경우 해당 개인정보 또는 개인정보파일을 다른 개인정보와 분리하여 저장·관리하고 있는가?
  3) 분리 보관하고 있는 개인정보에 대하여 법령에서 정한 목적 범위 내에서만 처리 가능하도록 관리하고 있는가?
  4) 분리 보관하고 있는 개인정보에 대하여 접근권한을 최소한의 인원으로 제한하고 있는가?', '보존 근거·기간표, 분리보관 설계·설정, 접근권한, 목적 내 이용기록, 보존기간 만료 파기 기록', ARRAY['3.4.2']::text[], ARRAY[]::text[], NULL, NULL, 'e6292446c79915efda302ad60108d79f169579db40523159c0de41ebcfda92ac') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000098', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000052' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000053', '050000000001', 'ISA-C-01', 'common', '위험관리 성과 평가·검토', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000053', '0.1', 'Information security assurance', '사이버보안 성과를 측정·평가하여 보안 정책·절차·우선순위와 자원 배분의 개선 결정을 지원한다.', '보안 목표에 연계한 성과·위험 지표와 측정 책임·주기를 정하고 운영활동을 기록·평가한다. 독립성·객관성·전문성을 갖춘 인력이 연 1회 이상 관리체계를 점검한다. 경영진이 성과와 문제점을 주기적으로 검토하여 정책·자원·절차를 조정하고 후속조치를 관리한다.', 'NIST Organizational Profile의 적용 범위에 포함된 관리체계와 통제의 설계·이행·효과성 평가 및 지속적 개선 활동에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '정보보호 관리체계 책임자 / 내부감사', '경영진, 통제 소유자, 개인정보보호, 위험관리, 법무·컴플라이언스, 외부 평가자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 독립성·역량을 갖춘 평가자가 계획된 기준과 표본으로 통제를 점검하고 부적합·위험·개선조치를 종결까지 추적한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 관리체계가 내부 정책 및 법적 요구사항에 따라 효과적으로 운영되고 있는지 독립성과 전문성이 확보된 인력을 구성하여 연 1회 이상 점검하고, 발견된 문제점을 경영진에게 보고하여야 한다. / 조직이 수립한 관리체계에 따라 상시적 또는 주기적으로 수행하여야 하는 운영활동 및 수행 내역은 식별 및 추적이 가능하도록 기록하여 관리하고, 경영진은 주기적으로 운영활동의 효과성을 확인하여 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 법적 요구사항 및 수립된 정책에 따라 정보보호 및 개인정보보호 관리체계가 효과적으로 운영되는지를 점검하기 위한 관리체계 점검기준, 범위, 주기, 점검인력 자격요건 등을 포함한 관리체계 점검 계획을 수립하고 있는가?
  2) 관리체계 점검 계획에 따라 독립성, 객관성 및 전문성이 확보된 인력을 구성하여 연 1회 이상 점검을 수행하고 발견된 문제점을 경영진에게 보고하고 있는가?
  3) 관리체계 운영을 위하여 주기적 또는 상시적으로 수행하여야 하는 정보보호 및 개인정보보호 활동을 문서화하여 관리하고 있는가?
  4) 위험관리 성과 평가·검토의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '점검·감사 계획, 평가 체크리스트, 인터뷰·표본 기록, 결과보고서, 시정조치대장, 경영검토 회의록. ISMS-P 1.4.2, 1.3.3 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['1.4.2', '1.3.3']::text[], ARRAY['GV.OV-03']::text[], NULL, NULL, '5a8b4f7705204e03338d78262f4779cab30c306f61cf80d7bf5ef842095df657') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000015', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000053' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000013', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000053' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000120', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000053' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000054', '050000000001', 'ISA-C-02', 'common', '평가에서 개선사항 식별', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000054', '0.1', 'Information security assurance', '평가 결과에서 개선사항을 식별하고 개선 효과를 검증하여 동일 문제의 재발을 방지한다.', '범위·기준·주기를 정하여 독립적이고 전문적인 관리체계 점검을 연 1회 이상 수행한다. 법적 준수검토와 평가·감사에서 발견한 문제의 근본 원인과 개선 우선순위를 분석한다. 책임자·기한·완료기준을 정하여 재발방지·개선대책을 이행하고 결과의 정확성·효과성을 검증하여 경영진에게 보고한다.
 최고경영자(CEO)와 경영진은 점검·감사 개선 결과의 정확성과 효과성을 검토하고 중대한 개선사항을 승인한다. 기존 통제 소유자는 실무 수행·보고 및 승인사항의 이행 책임을 유지한다.', 'NIST Organizational Profile의 적용 범위에 포함된 관리체계와 통제의 설계·이행·효과성 평가 및 지속적 개선 활동에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '정보보호 관리체계 책임자 / 내부감사', '최고경영자(CEO) / 경영진, 통제 소유자, 개인정보보호, 위험관리, 법무·컴플라이언스, 외부 평가자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 독립성·역량을 갖춘 평가자가 계획된 기준과 표본으로 통제를 점검하고 부적합·위험·개선조치를 종결까지 추적한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 법적 요구사항 준수검토 및 관리체계 점검을 통하여 식별된 관리체계상의 문제점에 대한 원인을 분석하고 재발방지 대책을 수립·이행하여야 하며, 경영진은 개선 결과의 정확성과 효과성 여부를 확인하여야 한다. / 관리체계가 내부 정책 및 법적 요구사항에 따라 효과적으로 운영되고 있는지 독립성과 전문성이 확보된 인력을 구성하여 연 1회 이상 점검하고, 발견된 문제점을 경영진에게 보고하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.
 최고경영자(CEO)·경영진의 검토·승인 범위와 위임전결 기준을 정하고 해당 결과를 기록한다.', '1) 법적 요구사항 준수검토 및 관리체계 점검을 통하여 식별된 관리체계상의 문제점에 대한 근본 원인을 분석하여 재발방지 및 개선 대책을 수립·이행하고 있는가?
  2) 재발방지 및 개선 결과의 정확성 및 효과성 여부를 확인하기 위한 기준과 절차를 마련하고 있는가?
  3) 법적 요구사항 및 수립된 정책에 따라 정보보호 및 개인정보보호 관리체계가 효과적으로 운영되는지를 점검하기 위한 관리체계 점검기준, 범위, 주기, 점검인력 자격요건 등을 포함한 관리체계 점검 계획을 수립하고 있는가?
  4) 평가에서 개선사항 식별의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 검토·승인 역할과 통제 소유자의 실무 책임이 구분되고 관련 기록이 관리되는가?', '점검·감사 계획, 평가 체크리스트, 인터뷰·표본 기록, 결과보고서, 시정조치대장, 경영검토 회의록. ISMS-P 1.4.3, 1.4.2 관련 정책·설정·운영기록의 최신본과 표본.
 최고경영자(CEO)·경영진 검토·승인 기록 및 위임전결 기준.', ARRAY['1.4.3', '1.4.2']::text[], ARRAY['ID.IM-01']::text[], NULL, NULL, '318a54d0d930e6428da0419b19439c392a9dbb45898f4bbc78a7382f36b39ce5') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000016', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000054' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000015', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000054' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000151', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000054' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000055', '050000000001', 'ISA-C-03', 'common', '보안 시험·훈련에서 개선사항 식별', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000055', '0.1', 'Information security assurance', '보안 시험·훈련 결과에서 개선사항이 식별되고 후속조치와 재검증으로 관리된다.', '정기 취약점 점검과 최신 취약점 영향분석을 수행하고 결과를 조치·보고한다. 관계부서·공급자와 보안시험 및 복구시험을 계획·수행하고 사고대응 모의훈련은 연 1회 이상 실시한다. 시험·훈련 결과와 과거 취약점 이력에서 개선사항을 도출하여 책임자·기한을 정하고 재검증한다. 환경·법률 변화를 함께 반영하여 대응체계와 복구전략을 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 관리체계와 통제의 설계·이행·효과성 평가 및 지속적 개선 활동에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '정보보호 관리체계 책임자 / 내부감사', '경영진, 통제 소유자, 개인정보보호, 위험관리, 법무·컴플라이언스, 외부 평가자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 독립성·역량을 갖춘 평가자가 계획된 기준과 표본으로 통제를 점검하고 부적합·위험·개선조치를 종결까지 추적한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보시스템의 취약점이 노출되어 있는지를 확인하기 위하여 정기적으로 취약점 점검을 수행하고, 발견된 취약점에 대해서는 신속하게 조치하여야 한다. 또한 최신 보안취약점의 발생 여부를 지속적으로 파악하고, 정보시스템에 미치는 영향을 분석하여 조치하여야 한다. / 침해사고 및 개인정보 유출사고 대응 절차를 임직원과 이해관계자가 숙지하도록 시나리오에 따른 모의훈련을 연 1회 이상 실시하고 훈련결과를 반영하여 대응체계를 개선하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보시스템 취약점 점검 절차를 수립하고, 정기적으로 점검을 수행하고 있는가?
  2) 발견된 취약점에 대한 조치를 수행하고, 그 결과를 책임자에게 보고하고 있는가?
  3) 최신 보안취약점 발생 여부를 지속적으로 파악하고, 정보시스템에 미치는 영향을 분석하여 조치하고 있는가?
  4) 보안 시험·훈련에서 개선사항 식별의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '점검·감사 계획, 평가 체크리스트, 인터뷰·표본 기록, 결과보고서, 시정조치대장, 경영검토 회의록. ISMS-P 2.11.2, 2.11.4, 2.12.2 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.11.2', '2.11.4', '2.12.2']::text[], ARRAY['ID.IM-02']::text[], NULL, NULL, 'c611ac9b45bed1cd39d54fab61c6a482ee004c7649ea0418658658869c10d61d') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000030', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000055' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000032', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000055' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000035', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000055' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000152', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000055' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000056', '050000000001', 'ISA-C-04', 'common', '운영 프로세스 수행에서 개선사항 식별', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000056', '0.1', 'Information security assurance', '운영 프로세스 수행 결과에서 개선기회와 결함이 식별되고 후속조치로 관리된다.', '보안·개인정보보호 운영활동을 기록하고 반복 장애·예외·지연 및 관계자 의견에서 개선사항을 식별한다. 법적 준수검토와 관리체계 점검의 문제를 포함하여 근본 원인과 재발방지대책을 수립·이행한다. 개선 효과를 검증하고 경영진의 주기적 검토 및 관계자·공급자와의 교훈 공유를 통해 운영절차를 보완한다.
 최고경영자(CEO)와 경영진은 운영활동과 개선 결과의 효과성을 정기 검토한다. 기존 통제 소유자는 실무 수행·보고 및 승인사항의 이행 책임을 유지한다.', 'NIST Organizational Profile의 적용 범위에 포함된 관리체계와 통제의 설계·이행·효과성 평가 및 지속적 개선 활동에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '정보보호 관리체계 책임자 / 내부감사', '최고경영자(CEO) / 경영진, 통제 소유자, 개인정보보호, 위험관리, 법무·컴플라이언스, 외부 평가자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 독립성·역량을 갖춘 평가자가 계획된 기준과 표본으로 통제를 점검하고 부적합·위험·개선조치를 종결까지 추적한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 조직이 수립한 관리체계에 따라 상시적 또는 주기적으로 수행하여야 하는 운영활동 및 수행 내역은 식별 및 추적이 가능하도록 기록하여 관리하고, 경영진은 주기적으로 운영활동의 효과성을 확인하여 관리하여야 한다. / 법적 요구사항 준수검토 및 관리체계 점검을 통하여 식별된 관리체계상의 문제점에 대한 원인을 분석하고 재발방지 대책을 수립·이행하여야 하며, 경영진은 개선 결과의 정확성과 효과성 여부를 확인하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.
 최고경영자(CEO)·경영진의 검토·승인 범위와 위임전결 기준을 정하고 해당 결과를 기록한다.', '1) 관리체계 운영을 위하여 주기적 또는 상시적으로 수행하여야 하는 정보보호 및 개인정보보호 활동을 문서화하여 관리하고 있는가?
  2) 경영진은 주기적으로 관리체계 운영활동의 효과성을 확인하고 이를 관리하고 있는가?
  3) 법적 요구사항 준수검토 및 관리체계 점검을 통하여 식별된 관리체계상의 문제점에 대한 근본 원인을 분석하여 재발방지 및 개선 대책을 수립·이행하고 있는가?
  4) 운영 프로세스 수행에서 개선사항 식별의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 검토·승인 역할과 통제 소유자의 실무 책임이 구분되고 관련 기록이 관리되는가?', '점검·감사 계획, 평가 체크리스트, 인터뷰·표본 기록, 결과보고서, 시정조치대장, 경영검토 회의록. ISMS-P 1.3.3, 1.4.3 관련 정책·설정·운영기록의 최신본과 표본.
 최고경영자(CEO)·경영진 검토·승인 기록 및 위임전결 기준.', ARRAY['1.3.3', '1.4.3']::text[], ARRAY['ID.IM-03']::text[], NULL, NULL, '4301bc2fd992de31bc8771bd62c10f6cbd2b53c6c11ead1b194a5bc5887861d6') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000013', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000056' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000016', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000056' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000153', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000056' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000057', '050000000001', 'ISA-C-05', 'common', '사고대응 등 사이버보안 계획 수립·전달·유지·개선', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000057', '0.1', 'Information security assurance', '사고대응·복구 등 사이버보안 계획이 수립·전달·유지되며 변화와 학습 결과에 따라 개선된다.', '재해·업무영향과 복구목표에 따라 사고대응·재해복구 등 보안계획을 수립·승인한다. 역할·연락망·보고·복구절차를 관계자에게 전달하고 외부 관제·공급자의 협조 책임을 계약에 반영한다. 사고대응 모의훈련을 연 1회 이상 수행한다. 훈련 결과와 환경 변화를 반영하여 계획을 정기적으로 검토·개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 관리체계와 통제의 설계·이행·효과성 평가 및 지속적 개선 활동에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '정보보호 관리체계 책임자 / 내부감사', '경영진, 통제 소유자, 개인정보보호, 위험관리, 법무·컴플라이언스, 외부 평가자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 독립성·역량을 갖춘 평가자가 계획된 기준과 표본으로 통제를 점검하고 부적합·위험·개선조치를 종결까지 추적한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 등을 예방하고 사고 발생 시 신속하고 효과적으로 대응할 수 있도록 내·외부 침해시도의 탐지·대응·분석 및 공유를 위한 체계와 절차를 수립하고, 관련 외부기관 및 전문가들과 협조체계를 구축하여야 한다. / 침해사고 및 개인정보 유출사고 대응 절차를 임직원과 이해관계자가 숙지하도록 시나리오에 따른 모의훈련을 연 1회 이상 실시하고 훈련결과를 반영하여 대응체계를 개선하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출사고를 예방하고 사고 발생 시 신속하고 효과적으로 대응하기 위한 체계와 절차를 마련하고 있는가?
  2) 보안관제서비스 등 외부 기관을 통하여 침해사고 대응체계를 구축·운영하는 경우 침해사고 대응절차의 세부사항을 계약서에 반영하고 있는가?
  3) 침해사고의 모니터링, 대응 및 처리를 위하여 외부전문가, 전문업체, 전문기관 등과의 협조체계를 수립하고 있는가?
  4) 사고대응 등 사이버보안 계획 수립·전달·유지·개선의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '점검·감사 계획, 평가 체크리스트, 인터뷰·표본 기록, 결과보고서, 시정조치대장, 경영검토 회의록. ISMS-P 2.11.1, 2.11.4, 2.12.1 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.11.1', '2.11.4', '2.12.1']::text[], ARRAY['ID.IM-04']::text[], NULL, NULL, 'ca17b6f206d549e650841a9384a13e3b52f6ac934a990aff0bc1fe8256470850') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000029', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000057' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000032', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000057' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000034', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000057' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000154', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000057' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000058', '050000000001', 'IEM-C-01', 'common', '다중 출처 정보의 상관 분석을 통한 탐지 정확도와 사건 가시성 향상', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000058', '0.1', 'Information security event management', '여러 시스템·도구·외부 출처의 보안정보가 상관 분석되어 이벤트 탐지 정확도와 사건 가시성이 향상된다.', '시스템·앱·네트워크·보안장비의 로그와 이벤트를 수집하고 외부 출처의 보안 정보와 연계하여 공통 시각·식별자를 기준으로 상관 분석한다. 표준시간 동기화를 주기 점검하고 로그의 법정 항목·보관기간 및 최소 접근권한을 적용하여 안전하게 보존한다. 상관 분석 결과에 따라 도출된 이상행위를 조사·조치하고 누락·시각 오차·오탐을 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 내·외부에 의한 침해시도, 개인정보유출 시도, 부정행위 등을 신속하게 탐지·대응할 수 있도록 네트워크 및 데이터 흐름 등을 수집하여 분석하며, 모니터링 및 점검 결과에 따른 사후조치는 적시에 이루어져야 한다. / 로그 및 접속기록의 정확성을 보장하고 신뢰성 있는 로그분석을 위하여 관련 정보시스템의 시각을 표준시각으로 동기화하고 주기적으로 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다. 다중 로그·경보·자산·사용자·외부 정보를 공통 식별자와 표준시각으로 연계해 상관규칙으로 사건 후보를 도출하고 오탐·누락을 개선한다.', '1) 내·외부에 의한 침해시도, 개인정보유출 시도, 부정행위 등 이상행위를 탐지할 수 있도록 주요 정보시스템, 응용프로그램, 네트워크, 보안시스템 등에서 발생한 네트워크 트래픽, 데이터 흐름, 이벤트 로그 등을 수집하여 분석 및 모니터링하고 있는가?
  2) 침해시도, 개인정보유출시도, 부정행위 등의 여부를 판단하기 위한 기준 및 임계치를 정의하고 이에 따라 이상행위의 판단 및 조사 등 후속 조치가 적시에 이루어지고 있는가?
  3) 정보시스템의 시간을 표준시간으로 동기화하고 있는가?
  4) 다중 출처 정보의 상관 분석을 통한 탐지 정확도와 사건 가시성 향상의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
  5) 상관분석 결과가 탐지 정확도 향상과 오탐 감소로 이어졌는지 측정·검토하는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.11.3, 2.9.6, 2.9.4 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.11.3', '2.9.6', '2.9.4']::text[], ARRAY['DE.AE-03']::text[], NULL, NULL, '29d2c74cb6662a03f4ac24d71d537bbb2e1f83278d32bb18951e41ad90f0b77b') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000031', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000058' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000079', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000058' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000077', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000058' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000103', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000058' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000059', '050000000001', 'IEM-C-02', 'common', '이벤트의 영향도와 범위 평가를 통한 대응 수준 및 우선순위 결정 지원', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000059', '0.1', 'Information security event management', '부정적 이벤트의 예상 영향과 확산 범위가 추정·검증되어 대응 수준과 우선순위 결정에 활용된다.', '이벤트가 자산·정보·서비스에 미칠 것으로 예상되는 영향의 크기와 전파 범위·심각도를 분석한다. 분석 결과를 바탕으로 필요한 대응의 수준과 우선순위를 결정한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 징후나 발생을 인지한 때에는 법적 통지 및 신고 의무를 준수하여야 하며, 절차에 따라 신속하게 대응 및 복구하고 사고분석 후 재발방지 대책을 수립하여 대응체계에 반영하여야 한다. / 침해사고 및 개인정보 유출 등을 예방하고 사고 발생 시 신속하고 효과적으로 대응할 수 있도록 내·외부 침해시도의 탐지·대응·분석 및 공유를 위한 체계와 절차를 수립하고, 관련 외부기관 및 전문가들과 협조체계를 구축하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출의 징후 또는 발생을 인지한 경우 정의된 침해사고 대응 절차에 따라 신속하게 대응 및 보고가 이루어지고 있는가?
  2) 개인정보 침해사고 발생 시 관련 법령에 따라 정보주체 통지 및 관계기관 신고 절차를 이행하고 있는가?
  3) 침해사고가 종결된 후 사고의 원인을 분석하여 그 결과를 보고하고 관련 조직 및 인력과 공유하고 있는가?
  4) 이벤트의 영향도와 범위 평가를 통한 대응 수준 및 우선순위 결정 지원의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.11.5, 2.11.1 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.11.5', '2.11.1']::text[], ARRAY['DE.AE-04']::text[], NULL, NULL, '431c1509fa959f90a78f34b90f93f4308081c327df1be9b36ce2989f2e5c25aa') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000059' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000029', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000059' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000104', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000059' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000060', '050000000001', 'IEM-C-03', 'common', '이벤트 정보의 적시 전달 및 대응 연계', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000060', '0.1', 'Information security event management', '부정적 이벤트 정보가 대응 권한이 있는 담당자와 보안도구에 적시에 전달된다.', '조직은 사고 의심 사항을 신속하게 접수하고 필요한 담당자에게 적시에 전달하기 위한 사고 보고·알림 체계를 운영한다. 이 체계에는 24시간 이용 가능한 신고 핫라인, 전용 이메일·포털, 보안관제 경보 및 비상연락망 등 조직 환경에 맞는 복수의 연락수단을 포함한다. 접수된 보고는 관련 자산, 중복 여부 및 사실관계를 확인하여 대응 필요성과 초기 심각도를 판단한다. 판단 결과에 따라 정해진 대응시간 내 사고대응 책임자·관련 부서·경영진에게 알리고, 미응답 또는 고위험 상황은 대체 담당자나 상위 책임자에게 즉시 보고하며 필요한 대외 통지·신고를 이행한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보시스템의 정상적인 사용을 보장하고 사용자 오·남용(비인가접속, 과다조회 등)을 방지하기 위하여 접근 및 사용에 대한 로그 검토기준을 수립하여 주기적으로 점검하며, 문제 발생 시 사후조치를 적시에 수행하여야 한다. / 침해사고 및 개인정보 유출 등을 예방하고 사고 발생 시 신속하고 효과적으로 대응할 수 있도록 내·외부 침해시도의 탐지·대응·분석 및 공유를 위한 체계와 절차를 수립하고, 관련 외부기관 및 전문가들과 협조체계를 구축하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보시스템 관련 오류, 오·남용(비인가접속, 과다조회 등), 부정행위 등 이상징후를 인지할 수 있도록 로그 검토 주기, 대상, 방법 등을 포함한 로그 검토 및 모니터링 절차를 수립·이행하고 있는가?
  2) 로그 검토 및 모니터링 결과를 책임자에게 보고하고 이상징후 발견 시 절차에 따라 대응하고 있는가?
  3) 개인정보처리시스템의 접속기록은 관련 법령에서 정한 주기에 따라 정기적으로 점검하고 있는가?
  4) 권한 있는 인력·도구에 이벤트 정보를 전달하여 적시 분석과 대응 보장의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.9.5, 2.11.1, 2.11.3 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.9.5', '2.11.1', '2.11.3']::text[], ARRAY['DE.AE-06']::text[], NULL, NULL, 'fac9d6170cd28b97bb1d7b3b6c26f19c5007ffc2cad2823518c32332b729196f') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000078', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000060' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000029', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000060' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000031', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000060' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000105', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000060' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000061', '050000000001', 'IEM-C-04', 'common', '네트워크·네트워크 서비스의 이상 및 침해 징후에 대한 적시 탐지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000061', '0.1', 'Information security event management', '유·무선 네트워크와 네트워크 서비스의 이상 및 침해 징후가 적시에 탐지된다.', '유무선 네트워크·서비스·외부 연결과 로그를 모니터링하여 승인 기준 및 이상행위 임계치와 비교한다. 인터넷 접속정책과 해당 법정 망 차단 요구를 적용하여 불필요하거나 비인가된 접속을 통제한다. 보안시스템의 접근권한·정책 변경·예외를 승인 절차로 관리하고 타당성을 주기 검토한다. 정해진 주기로 로그를 점검하고 이상징후를 조사·보고·조치한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 내·외부에 의한 침해시도, 개인정보유출 시도, 부정행위 등을 신속하게 탐지·대응할 수 있도록 네트워크 및 데이터 흐름 등을 수집하여 분석하며, 모니터링 및 점검 결과에 따른 사후조치는 적시에 이루어져야 한다. / 인터넷을 통한 정보 유출, 악성코드 감염, 내부망 침투 등을 예방하기 위하여 주요 정보시스템, 주요 직무 수행 및 개인정보 취급 단말기 등에 대한 인터넷 접속 또는 서비스 (P2P, 웹하드, 메신저 등)를 제한하는 등 인터넷 접속 통제 정책을 수립·이행하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다. 모니터링 범위에는 유·무선 네트워크, 통신·데이터 흐름, DNS·BGP 등 네트워크 서비스와 비인가·rogue 네트워크를 포함한다.', '1) 내·외부에 의한 침해시도, 개인정보유출 시도, 부정행위 등 이상행위를 탐지할 수 있도록 주요 정보시스템, 응용프로그램, 네트워크, 보안시스템 등에서 발생한 네트워크 트래픽, 데이터 흐름, 이벤트 로그 등을 수집하여 분석 및 모니터링하고 있는가?
  2) 침해시도, 개인정보유출시도, 부정행위 등의 여부를 판단하기 위한 기준 및 임계치를 정의하고 이에 따라 이상행위의 판단 및 조사 등 후속 조치가 적시에 이루어지고 있는가?
  3) 주요 직무 수행 및 개인정보 취급 단말기 등 업무용 PC의 인터넷 접속에 대한 통제정책을 수립·이행하고 있는가?
  4) 네트워크·네트워크 서비스의 이상 및 침해 징후에 대한 적시 탐지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.11.3, 2.6.7, 2.10.1, 2.9.5 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.11.3', '2.6.7', '2.10.1', '2.9.5']::text[], ARRAY['DE.CM-01']::text[], NULL, NULL, 'a3319b80a7853d89096997ab43643a0c7f4f1d511516b4a9deae48572f518544') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000031', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000061' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000065', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000061' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000020', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000061' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000078', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000061' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000108', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000061' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000062', '050000000001', 'IEM-C-05', 'common', '인력 활동 및 기술 사용의 이상 탐지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000062', '0.1', 'Information security event management', '인력의 활동과 기술 사용이 모니터링되어 잠재적으로 부정적인 사이버보안 이벤트를 식별할 수 있다.', '사용자 활동과 정보조회·공유·반출·원격접속을 모니터링하고 법정 주기를 포함한 로그 점검을 수행한다. 외부망 원격운영은 원칙적으로 금지하고 불가피한 예외와 내부 원격업무에는 승인·단말 제한·보완대책을 적용한다. 개인·공용 업무환경, 출력물 및 업무용 단말의 접근·설정·분실·유출 보호대책을 운영한다. 이상행위를 조사·보고·조치하고 단말·업무환경의 보호대책 준수 여부를 주기 점검한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보시스템의 정상적인 사용을 보장하고 사용자 오·남용(비인가접속, 과다조회 등)을 방지하기 위하여 접근 및 사용에 대한 로그 검토기준을 수립하여 주기적으로 점검하며, 문제 발생 시 사후조치를 적시에 수행하여야 한다. / 내·외부에 의한 침해시도, 개인정보유출 시도, 부정행위 등을 신속하게 탐지·대응할 수 있도록 네트워크 및 데이터 흐름 등을 수집하여 분석하며, 모니터링 및 점검 결과에 따른 사후조치는 적시에 이루어져야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보시스템 관련 오류, 오·남용(비인가접속, 과다조회 등), 부정행위 등 이상징후를 인지할 수 있도록 로그 검토 주기, 대상, 방법 등을 포함한 로그 검토 및 모니터링 절차를 수립·이행하고 있는가?
  2) 로그 검토 및 모니터링 결과를 책임자에게 보고하고 이상징후 발견 시 절차에 따라 대응하고 있는가?
  3) 개인정보처리시스템의 접속기록은 관련 법령에서 정한 주기에 따라 정기적으로 점검하고 있는가?
  4) 사용자 활동·기술 사용의 이상 및 잠재적 내부 위협 탐지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.9.5, 2.11.3, 2.6.6, 2.4.7, 2.10.6 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.9.5', '2.11.3', '2.6.6', '2.4.7', '2.10.6']::text[], ARRAY['DE.CM-03']::text[], NULL, NULL, 'ad8cc35d2569bbcdbeed29d851fc01f1aad115e4acebaaf9911e1386952e0e44') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000078', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000062' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000031', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000062' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000064', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000062' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000052', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000062' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000025', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000062' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000110', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000062' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000063', '050000000001', 'IEM-C-06', 'common', '엔드포인트·플랫폼·실행 환경 전반의 이상 및 침해 징후 탐지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000063', '0.1', 'Information security event management', '컴퓨팅 하드웨어·소프트웨어·실행환경과 관련 데이터의 이상 및 침해 징후가 탐지된다.', '엔드포인트·서버·실행환경의 데이터와 로그를 모니터링하여 침해·구성 이탈·악성코드 징후를 탐지한다. 보안시스템의 최소 접근권한·정책 변경·예외를 통제하고 보안프로그램을 최신 상태로 유지한다. 법정 주기를 포함한 로그 점검과 이상행위 판단·조사를 수행한다. 감염·침해 발견 시 격리·피해 최소화 조치를 수행하고 결과를 보고하여 탐지·대응 정책을 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보시스템의 정상적인 사용을 보장하고 사용자 오·남용(비인가접속, 과다조회 등)을 방지하기 위하여 접근 및 사용에 대한 로그 검토기준을 수립하여 주기적으로 점검하며, 문제 발생 시 사후조치를 적시에 수행하여야 한다. / 보안시스템 유형별로 관리자 지정, 최신 정책 업데이트, 룰셋 변경, 이벤트 모니터링 등의 운영절차를 수립·이행하고 보안시스템별 정책적용 현황을 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보시스템 관련 오류, 오·남용(비인가접속, 과다조회 등), 부정행위 등 이상징후를 인지할 수 있도록 로그 검토 주기, 대상, 방법 등을 포함한 로그 검토 및 모니터링 절차를 수립·이행하고 있는가?
  2) 로그 검토 및 모니터링 결과를 책임자에게 보고하고 이상징후 발견 시 절차에 따라 대응하고 있는가?
  3) 개인정보처리시스템의 접속기록은 관련 법령에서 정한 주기에 따라 정기적으로 점검하고 있는가?
  4) 엔드포인트·플랫폼·실행 환경 전반의 이상 및 침해 징후 탐지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.9.5, 2.10.1, 2.10.9, 2.11.3 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.9.5', '2.10.1', '2.10.9', '2.11.3']::text[], ARRAY['DE.CM-09']::text[], NULL, NULL, 'd510d651274a759e3f2718d2cccb4797ba44795fc2659a1f4138c91278643f2a') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000078', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000063' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000020', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000063' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000028', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000063' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000031', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000063' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000112', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000063' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000064', '050000000001', 'IEM-C-07', 'common', '로그의 생성과 가용성 확보를 통한 지속적 탐지·분석 지원', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000064', '0.1', 'Information security event management', '지속적 보안 모니터링에 필요한 로그가 생성·보호되고 대응 권한이 있는 담당자와 보안도구가 활용할 수 있다.', '탐지·분석에 필요한 시스템 로그의 항목·수집경로·보관정책을 결정한 후 로그를 생성·전달한다. 표준시간 동기화와 개인정보 접속기록의 법정 항목·보관기간을 적용하고 정상 작동을 주기 점검한다. 로그의 최소 접근권한과 위변조·분실 방지대책을 적용하며 수집 중단·누락·오남용을 조치한다. 보안시스템의 접근권한·정책·예외를 승인 절차로 관리하고 타당성을 주기 검토한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 서버, 응용프로그램, 보안시스템, 네트워크시스템 등 정보시스템에 대한 사용자 접속기록, 시스템로그, 권한부여 내역 등의 로그유형, 보존기간, 보존방법 등을 정하고 위·변조, 도난, 분실되지 않도록 안전하게 보존·관리하여야 한다. / 로그 및 접속기록의 정확성을 보장하고 신뢰성 있는 로그분석을 위하여 관련 정보시스템의 시각을 표준시각으로 동기화하고 주기적으로 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 서버, 응용프로그램, 보안시스템, 네트워크시스템 등 정보시스템에 대한 로그관리 절차를 수립하고 이에 따라 필요한 로그를 생성하여 보관하고 있는가?
  2) 정보시스템의 로그기록은 위 ·변조 및 도난, 분실되지 않도록 안전하게 보관하고 로그기록에 대한 접근권한은 최소화하여 부여하고 있는가?
  3) 개인정보처리시스템에 대한 접속기록은 법적 요구사항을 준수할 수 있도록 필요한 항목을 모두 포함하여 일정기간 안전하게 보관하고 있는가?
  4) 로그의 생성과 가용성 확보를 통한 지속적 탐지·분석 지원의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.9.4, 2.9.6, 2.10.1 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.9.4', '2.9.6', '2.10.1']::text[], ARRAY['PR.PS-04']::text[], NULL, NULL, 'da134b7ca771aa2087f7e233525efe4191088ee61b5074c3017d9c7c0cb7254e') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000077', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000064' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000079', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000064' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000020', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000064' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000184', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000064' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000065', '050000000001', 'IEM-C-08', 'common', '사고 경위와 근본 원인 규명을 통한 대응·재발 방지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000065', '0.1', 'Information security event management', '사고의 행위와 전개 과정이 재구성되고 근본 원인이 분석되어 대응과 재발방지에 활용된다.', '표준시간에 동기화된 로그·증거를 법정 요건에 맞게 수집·보존하고 접근과 위변조를 통제한다. 사고 경위와 관련 행위를 재구성하여 기술적·조직적 근본 원인을 분석한다. 분석에 따라 신속히 대응·보고하고 적용되는 법정 통지·신고를 이행한다. 원인과 결과를 공유하고 책임·기한을 정하여 재발방지대책과 대응절차 개선을 관리한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 징후나 발생을 인지한 때에는 법적 통지 및 신고 의무를 준수하여야 하며, 절차에 따라 신속하게 대응 및 복구하고 사고분석 후 재발방지 대책을 수립하여 대응체계에 반영하여야 한다. / 서버, 응용프로그램, 보안시스템, 네트워크시스템 등 정보시스템에 대한 사용자 접속기록, 시스템로그, 권한부여 내역 등의 로그유형, 보존기간, 보존방법 등을 정하고 위·변조, 도난, 분실되지 않도록 안전하게 보존·관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출의 징후 또는 발생을 인지한 경우 정의된 침해사고 대응 절차에 따라 신속하게 대응 및 보고가 이루어지고 있는가?
  2) 개인정보 침해사고 발생 시 관련 법령에 따라 정보주체 통지 및 관계기관 신고 절차를 이행하고 있는가?
  3) 침해사고가 종결된 후 사고의 원인을 분석하여 그 결과를 보고하고 관련 조직 및 인력과 공유하고 있는가?
  4) 사고 경위와 Root Cause 규명을 통한 효과적 대응·재발 방지 지원의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.11.5, 2.9.4, 2.9.6 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.11.5', '2.9.4', '2.9.6']::text[], ARRAY['RS.AN-03']::text[], NULL, NULL, '249c572423e5a6e2181dbd599fc52d1daa219184e70c88568d48eedfa8c3cfb1') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000065' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000077', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000065' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000079', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000065' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000195', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000065' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000066', '050000000001', 'IEM-C-09', 'common', '조사 활동의 추적 가능성과 조사 기록의 증거 신뢰성 보장', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000066', '0.1', 'Information security event management', '사고 조사 활동이 추적 가능하게 기록되고 조사 기록의 무결성과 취급 이력이 보존된다.', '사고 조사·대응의 수행 주체·시각·대상·행위·결과와 변경·인계 이력을 기록한다. 필요한 로그와 조사 기록을 법정 요건에 맞게 보존하고 최소 접근권한으로 출처·무결성을 보호한다. 기록을 바탕으로 대응·보고와 필요한 법정 통지·신고를 수행한다. 사고 원인과 처리 결과를 공유하여 재발방지대책과 대응절차를 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 징후나 발생을 인지한 때에는 법적 통지 및 신고 의무를 준수하여야 하며, 절차에 따라 신속하게 대응 및 복구하고 사고분석 후 재발방지 대책을 수립하여 대응체계에 반영하여야 한다. / 서버, 응용프로그램, 보안시스템, 네트워크시스템 등 정보시스템에 대한 사용자 접속기록, 시스템로그, 권한부여 내역 등의 로그유형, 보존기간, 보존방법 등을 정하고 위·변조, 도난, 분실되지 않도록 안전하게 보존·관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출의 징후 또는 발생을 인지한 경우 정의된 침해사고 대응 절차에 따라 신속하게 대응 및 보고가 이루어지고 있는가?
  2) 개인정보 침해사고 발생 시 관련 법령에 따라 정보주체 통지 및 관계기관 신고 절차를 이행하고 있는가?
  3) 침해사고가 종결된 후 사고의 원인을 분석하여 그 결과를 보고하고 관련 조직 및 인력과 공유하고 있는가?
  4) 조사 활동의 추적 가능성과 조사 기록의 증거 신뢰성 보장의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.11.5, 2.9.4 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.11.5', '2.9.4']::text[], ARRAY['RS.AN-06']::text[], NULL, NULL, '1d69a9672f87383eef609f9eef6be4f062cb13de03c1c337e8a4eb759cecec1c') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000066' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000077', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000066' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000196', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000066' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000067', '050000000001', 'IEM-C-10', 'common', '사고 데이터·메타데이터 수집 및 증거 신뢰성 확보', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000067', '0.1', 'Information security event management', '사고 관련 데이터와 메타데이터의 무결성·출처·취급 이력이 보존된다.', '사고 관련 데이터·로그와 수집자·시각·도구 등 메타데이터를 수집하여 원본과 분석본을 구분한다. 법정 보관요건과 최소 접근권한을 적용하고 무결성 검증·인계 이력으로 증거의 출처와 연속성을 보존한다. 증거를 활용하여 대응·보고와 필요한 법정 통지·신고를 수행한다. 원인과 처리 결과를 분석·공유하여 재발방지대책과 대응절차를 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 징후나 발생을 인지한 때에는 법적 통지 및 신고 의무를 준수하여야 하며, 절차에 따라 신속하게 대응 및 복구하고 사고분석 후 재발방지 대책을 수립하여 대응체계에 반영하여야 한다. / 서버, 응용프로그램, 보안시스템, 네트워크시스템 등 정보시스템에 대한 사용자 접속기록, 시스템로그, 권한부여 내역 등의 로그유형, 보존기간, 보존방법 등을 정하고 위·변조, 도난, 분실되지 않도록 안전하게 보존·관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출의 징후 또는 발생을 인지한 경우 정의된 침해사고 대응 절차에 따라 신속하게 대응 및 보고가 이루어지고 있는가?
  2) 개인정보 침해사고 발생 시 관련 법령에 따라 정보주체 통지 및 관계기관 신고 절차를 이행하고 있는가?
  3) 침해사고가 종결된 후 사고의 원인을 분석하여 그 결과를 보고하고 관련 조직 및 인력과 공유하고 있는가?
  4) 사고 증거의 완전성·무결성·출처 신뢰성 확보의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.11.5, 2.9.4 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.11.5', '2.9.4']::text[], ARRAY['RS.AN-07']::text[], NULL, NULL, '8771059408de95088ac515710e630f9b2883c61d275cdb7e620121370414b0b6') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000067' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000077', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000067' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000197', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000067' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000068', '050000000001', 'IEM-C-11', 'common', '사고 규모의 정확한 평가를 통한 대응 범위와 자원 수준 결정 지원', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000068', '0.1', 'Information security event management', '사고의 규모와 심각도가 추정·검증되어 대응 범위와 자원 배분에 활용된다.', '대내외 협조체계에 따라 확인된 피해와 잠재적 공격 대상을 구분하여 연계 자산·계정·정보를 조사한다. 침해 지표와 증거로 사고 규모 추정을 검증·갱신하여 대응 범위와 자원을 결정한다. 신속한 대응·보고 및 적용되는 법정 통지·신고를 이행한다. 사고 원인과 처리 결과를 공유하여 재발방지대책과 대응절차를 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 징후나 발생을 인지한 때에는 법적 통지 및 신고 의무를 준수하여야 하며, 절차에 따라 신속하게 대응 및 복구하고 사고분석 후 재발방지 대책을 수립하여 대응체계에 반영하여야 한다. / 침해사고 및 개인정보 유출 등을 예방하고 사고 발생 시 신속하고 효과적으로 대응할 수 있도록 내·외부 침해시도의 탐지·대응·분석 및 공유를 위한 체계와 절차를 수립하고, 관련 외부기관 및 전문가들과 협조체계를 구축하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출의 징후 또는 발생을 인지한 경우 정의된 침해사고 대응 절차에 따라 신속하게 대응 및 보고가 이루어지고 있는가?
  2) 개인정보 침해사고 발생 시 관련 법령에 따라 정보주체 통지 및 관계기관 신고 절차를 이행하고 있는가?
  3) 침해사고가 종결된 후 사고의 원인을 분석하여 그 결과를 보고하고 관련 조직 및 인력과 공유하고 있는가?
  4) 사고 규모의 정확한 평가를 통한 대응 범위와 자원 수준 결정 지원의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.11.5, 2.11.1 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.11.5', '2.11.1']::text[], ARRAY['RS.AN-08']::text[], NULL, NULL, '26199df6fe1400d960f15e6ddaa550bccb1f2ed86363cf2898827ba3f0b0bc17') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000068' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000029', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000068' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000198', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000068' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000069', '050000000001', 'IEM-C-12', 'common', '사고 관계자의 적시 인지와 의무 이행을 위한 사고 통지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000069', '0.1', 'Information security event management', '사고 관련 내부·외부 이해관계자가 법령·규정·정책·절차에 따라 적시에 통지받는다.', '대내외 사고대응 체계와 계약에 통지 대상·책임·내용·채널·기한을 정한다. 사고 인지시각을 기록하고 신속한 대응·보고 및 법정 정보주체 통지·관계기관 신고를 수행한다. 확인된 사실을 전달하고 추가 통지·정정·수신 여부를 추적한다. 종결 후 원인과 처리 결과를 공유하여 재발방지대책과 대응절차를 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 징후나 발생을 인지한 때에는 법적 통지 및 신고 의무를 준수하여야 하며, 절차에 따라 신속하게 대응 및 복구하고 사고분석 후 재발방지 대책을 수립하여 대응체계에 반영하여야 한다. / 침해사고 및 개인정보 유출 등을 예방하고 사고 발생 시 신속하고 효과적으로 대응할 수 있도록 내·외부 침해시도의 탐지·대응·분석 및 공유를 위한 체계와 절차를 수립하고, 관련 외부기관 및 전문가들과 협조체계를 구축하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출의 징후 또는 발생을 인지한 경우 정의된 침해사고 대응 절차에 따라 신속하게 대응 및 보고가 이루어지고 있는가?
  2) 개인정보 침해사고 발생 시 관련 법령에 따라 정보주체 통지 및 관계기관 신고 절차를 이행하고 있는가?
  3) 침해사고가 종결된 후 사고의 원인을 분석하여 그 결과를 보고하고 관련 조직 및 인력과 공유하고 있는가?
  4) 사고 관계자의 적시 인지와 의무 이행을 위한 체계적 Incident Notification의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.11.5, 2.11.1 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.11.5', '2.11.1']::text[], ARRAY['RS.CO-02']::text[], NULL, NULL, 'c621676dafcada2ebfbac89a73db0443d7a4af70340b5979c1f45c722995db68') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000069' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000029', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000069' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000199', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000069' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000070', '050000000001', 'IEM-C-13', 'common', '대응 협업과 의사결정을 위한 통제된 사고 정보 공유 보장', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000070', '0.1', 'Information security event management', '사고 대응에 필요한 정보가 승인된 범위와 방법으로 관련 이해관계자에게 공유된다.', '사고대응 협조체계와 계약·협약에 정보 수신자·분류·공유범위·전달 절차를 정한다. 민감정보를 최소화하여 사고 현황·침해 지표·지원 요청을 안전하게 공유하고 대응을 조율한다. 필요한 사고 보고와 법정 통지·신고를 이행한다. 원인과 처리 결과를 공유하여 재발방지대책과 대응절차를 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 등을 예방하고 사고 발생 시 신속하고 효과적으로 대응할 수 있도록 내·외부 침해시도의 탐지·대응·분석 및 공유를 위한 체계와 절차를 수립하고, 관련 외부기관 및 전문가들과 협조체계를 구축하여야 한다. / 침해사고 및 개인정보 유출 징후나 발생을 인지한 때에는 법적 통지 및 신고 의무를 준수하여야 하며, 절차에 따라 신속하게 대응 및 복구하고 사고분석 후 재발방지 대책을 수립하여 대응체계에 반영하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출사고를 예방하고 사고 발생 시 신속하고 효과적으로 대응하기 위한 체계와 절차를 마련하고 있는가?
  2) 보안관제서비스 등 외부 기관을 통하여 침해사고 대응체계를 구축·운영하는 경우 침해사고 대응절차의 세부사항을 계약서에 반영하고 있는가?
  3) 침해사고의 모니터링, 대응 및 처리를 위하여 외부전문가, 전문업체, 전문기관 등과의 협조체계를 수립하고 있는가?
  4) 대응 협업과 의사결정을 위한 통제된 사고 정보 공유 보장의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.11.1, 2.11.5 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.11.1', '2.11.5']::text[], ARRAY['RS.CO-03']::text[], NULL, NULL, '92f051be8d4685a8004b52f0637cc2a441606947137b7f2077480eb67e84cf7a') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000029', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000070' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000070' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000200', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000070' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000071', '050000000001', 'IEM-C-14', 'common', '선언된 사고에 대한 대응 계획의 신속한 실행과 대내외 협업 보장', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000071', '0.1', 'Information security event management', '선언된 사고에 대해 대응계획이 실행되고 관련 제3자와 역할·연락·조치가 조정된다.', '내부 조직과 외부 관제·공급자의 역할·계약·협조절차를 포함한 사고대응 체계를 마련한다. 사고 선언 시 책임자를 지정하여 대응계획을 실행하고 필요 시 업무연속성·재해복구 계획을 연계한다. 대응·복구와 필요한 보고·법정 통지·신고를 수행한다. 종결 후 원인과 결과를 공유하여 재발방지대책과 대응절차를 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 등을 예방하고 사고 발생 시 신속하고 효과적으로 대응할 수 있도록 내·외부 침해시도의 탐지·대응·분석 및 공유를 위한 체계와 절차를 수립하고, 관련 외부기관 및 전문가들과 협조체계를 구축하여야 한다. / 침해사고 및 개인정보 유출 징후나 발생을 인지한 때에는 법적 통지 및 신고 의무를 준수하여야 하며, 절차에 따라 신속하게 대응 및 복구하고 사고분석 후 재발방지 대책을 수립하여 대응체계에 반영하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출사고를 예방하고 사고 발생 시 신속하고 효과적으로 대응하기 위한 체계와 절차를 마련하고 있는가?
  2) 보안관제서비스 등 외부 기관을 통하여 침해사고 대응체계를 구축·운영하는 경우 침해사고 대응절차의 세부사항을 계약서에 반영하고 있는가?
  3) 침해사고의 모니터링, 대응 및 처리를 위하여 외부전문가, 전문업체, 전문기관 등과의 협조체계를 수립하고 있는가?
  4) 선언된 사고에 대한 대응 계획의 신속한 실행과 대내외 협업 보장의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.11.1, 2.11.5 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.11.1', '2.11.5']::text[], ARRAY['RS.MA-01']::text[], NULL, NULL, 'd5d8bb25a0bd3b96648376c0cae7fd62845365501b5f6cf2c4b885fa7ef41efb') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000029', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000071' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000071' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000201', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000071' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000072', '050000000001', 'IEM-C-15', 'common', '사고의 일관된 분류와 위험 기반 대응 우선순위 설정', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000072', '0.1', 'Information security event management', '사고가 유형·영향·긴급도에 따라 일관되게 분류되고 대응 우선순위가 결정된다.', '사고대응 체계와 대내외 협조절차에 사고 유형·심각도·분류 기준을 정한다. 영향 범위·시간 민감도·위험에 따라 우선순위와 대응전략을 결정하고 판단 근거를 기록한다. 우선순위에 따라 신속히 대응·보고하고 필요한 법정 통지·신고를 이행한다. 원인과 결과를 공유하여 재발방지대책과 분류·대응절차를 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 등을 예방하고 사고 발생 시 신속하고 효과적으로 대응할 수 있도록 내·외부 침해시도의 탐지·대응·분석 및 공유를 위한 체계와 절차를 수립하고, 관련 외부기관 및 전문가들과 협조체계를 구축하여야 한다. / 침해사고 및 개인정보 유출 징후나 발생을 인지한 때에는 법적 통지 및 신고 의무를 준수하여야 하며, 절차에 따라 신속하게 대응 및 복구하고 사고분석 후 재발방지 대책을 수립하여 대응체계에 반영하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출사고를 예방하고 사고 발생 시 신속하고 효과적으로 대응하기 위한 체계와 절차를 마련하고 있는가?
  2) 보안관제서비스 등 외부 기관을 통하여 침해사고 대응체계를 구축·운영하는 경우 침해사고 대응절차의 세부사항을 계약서에 반영하고 있는가?
  3) 침해사고의 모니터링, 대응 및 처리를 위하여 외부전문가, 전문업체, 전문기관 등과의 협조체계를 수립하고 있는가?
  4) 사고의 일관된 분류와 위험 기반 대응 우선순위 설정의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.11.1, 2.11.5 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.11.1', '2.11.5']::text[], ARRAY['RS.MA-03']::text[], NULL, NULL, '7d3106560c57b66b8b6bad729e0f848e5e3ff617087c14d9feb9b81588d90086') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000029', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000072' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000072' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000203', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000072' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000073', '050000000001', 'IEM-C-16', 'common', '사고 수준에 맞는 책임·권한·자원의 적시 투입 보장', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000073', '0.1', 'Information security event management', '사고의 심각도와 영향에 따라 적절한 책임자·권한·자원이 적시에 상향 배정된다.', '사고대응의 의사결정 책임·권한과 기술지원 확대·경영진 상향보고 기준을 문서화한다. 사고 심각도와 처리지연을 추적하여 필요한 내부·외부 지원과 자원을 요청한다. 경영진의 검토·승인 및 조치 결과를 기록하고 외부 대응조직과의 계약·협조절차를 유지한다.
 최고경영자(CEO)와 경영진은 사고 심각도와 위임전결 기준에 따라 중대 사고의 대응 방향과 추가 자원 투입을 승인한다. 기존 통제 소유자는 실무 수행·보고 및 승인사항의 이행 책임을 유지한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', '최고경영자(CEO) / 경영진, CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 최고경영자는 정보보호 및 개인정보보호 관리체계의 수립과 운영활동 전반에 경영진의 참여가 이루어질 수 있도록 보고 및 의사결정 체계를 수립하여 운영하여야 한다. / 침해사고 및 개인정보 유출 등을 예방하고 사고 발생 시 신속하고 효과적으로 대응할 수 있도록 내·외부 침해시도의 탐지·대응·분석 및 공유를 위한 체계와 절차를 수립하고, 관련 외부기관 및 전문가들과 협조체계를 구축하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.
 최고경영자(CEO)·경영진의 검토·승인 범위와 위임전결 기준을 정하고 해당 결과를 기록한다.', '1) 정보보호 및 개인정보보호 관리체계의 수립 및 운영활동 전반에 경영진의 참여가 이루어질 수 있도록 보고 및 의사결정 등의 책임과 역할을 문서화하고 있는가?
  2) 경영진이 정보보호 및 개인정보보호 활동에 관한 의사결정에 적극적으로 참여할 수 있는 보고, 검토 및 승인 절차를 수립·이행하고 있는가?
  3) 침해사고 및 개인정보 유출사고를 예방하고 사고 발생 시 신속하고 효과적으로 대응하기 위한 체계와 절차를 마련하고 있는가?
  4) 사고 수준에 맞는 책임·권한·자원의 적시 투입 보장의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
  5) 사고 심각도별 에스컬레이션 기준과 최종 승인 주체가 정의되어 있는가?
 추가 확인) 최고경영자(CEO)·경영진의 검토·승인 역할과 통제 소유자의 실무 책임이 구분되고 관련 기록이 관리되는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 1.1.1, 2.11.1 관련 정책·설정·운영기록의 최신본과 표본. 상향보고·자원 요청·최종 승인 및 조치 결과 기록.
 최고경영자(CEO)·경영진 검토·승인 기록 및 위임전결 기준.', ARRAY['1.1.1', '2.11.1']::text[], ARRAY['RS.MA-04']::text[], NULL, NULL, '27a388edcbc489cce000a5fd954d8a0e47307452a86cf327be249ef36938722e') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000001', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000073' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000029', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000073' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000204', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000073' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000074', '050000000001', 'IEM-C-17', 'common', '정의된 기준에 따른 일관된 사고 복구 개시', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000074', '0.1', 'Information security event management', '정의된 복구 착수 기준에 따라 사고 대응에서 복구 단계로 일관되게 전환된다.', '사고에 신속히 대응·보고하고 적용되는 법정 통지·신고를 이행한다. 확인된 피해·격리·원인 조치·복원 자원과 재침해 위험을 복구 개시 기준에 따라 평가한다. 권한자가 개시·보류를 결정하여 근거를 기록하고 복구 조직에 인계한다. 종결 후 원인과 결과를 공유하여 재발방지대책과 대응·복구절차를 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 징후나 발생을 인지한 때에는 법적 통지 및 신고 의무를 준수하여야 하며, 절차에 따라 신속하게 대응 및 복구하고 사고분석 후 재발방지 대책을 수립하여 대응체계에 반영하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출의 징후 또는 발생을 인지한 경우 정의된 침해사고 대응 절차에 따라 신속하게 대응 및 보고가 이루어지고 있는가?
  2) 개인정보 침해사고 발생 시 관련 법령에 따라 정보주체 통지 및 관계기관 신고 절차를 이행하고 있는가?
  3) 침해사고가 종결된 후 사고의 원인을 분석하여 그 결과를 보고하고 관련 조직 및 인력과 공유하고 있는가?
  4) 정의된 기준에 따른 일관되고 적절한 Incident Recovery 개시의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.11.5 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.11.5']::text[], ARRAY['RS.MA-05']::text[], NULL, NULL, 'b806ca16d2e604ed8477f596bb94136730c7949d6bbf9a325170c9da4c392a21') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000074' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000205', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000074' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000075', '050000000001', 'IEM-C-18', 'common', '사고 확산 차단과 추가 피해 최소화를 위한 격리 및 확산 방지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000075', '0.1', 'Information security event management', '사고의 영향 범위가 신속히 격리·통제되어 추가 확산과 피해가 최소화된다.', '사고 유형과 업무 영향을 고려하여 계정 차단·네트워크 격리 등 확산방지 조치를 신속히 수행한다. 조치 권한과 중단 영향을 관리하고 격리 효과·잔여 확산·해제 조건을 확인한다. 필요한 사고 보고와 법정 통지·신고를 이행한다. 원인과 처리 결과를 공유하여 재발방지대책과 대응절차를 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 징후나 발생을 인지한 때에는 법적 통지 및 신고 의무를 준수하여야 하며, 절차에 따라 신속하게 대응 및 복구하고 사고분석 후 재발방지 대책을 수립하여 대응체계에 반영하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출의 징후 또는 발생을 인지한 경우 정의된 침해사고 대응 절차에 따라 신속하게 대응 및 보고가 이루어지고 있는가?
  2) 개인정보 침해사고 발생 시 관련 법령에 따라 정보주체 통지 및 관계기관 신고 절차를 이행하고 있는가?
  3) 침해사고가 종결된 후 사고의 원인을 분석하여 그 결과를 보고하고 관련 조직 및 인력과 공유하고 있는가?
  4) 사고 확산 차단과 추가 피해 최소화를 위한 신속한 Containment의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. ISMS-P 2.11.5 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.11.5']::text[], ARRAY['RS.MI-01']::text[], NULL, NULL, '4d5f5608141049d1f4f2538b857a4eb86ca2f3ec541c6fd6f90cd38240eb32ec') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000075' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000206', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000075' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000076', '050000000001', 'IEM-E-01', 'enhancement', '이벤트 분석 접근방식', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000076', '0.1', 'Information security event management', '잠재적으로 부정적인 이벤트의 관련 행위·진행 과정·보안상 의미가 분석된다.', '시스템·네트워크 로그와 최신 위협정보를 수집·분석하여 관련 행위·주체·기법·침해 지표를 파악한다. 판단기준·임계치와 법정 점검주기를 적용하고 자동 감시가 어려운 대상은 수동 검토한다. 분석 근거를 보고하여 조사·대응 및 필요한 법정 통지·신고를 수행한다. 사고 원인과 결과를 공유하여 탐지규칙·대응절차·재발방지대책을 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 트리아지, 활동·대상·패턴·맥락 분석과 분석결과 기록 절차를 세분화한다. 3) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 이벤트 분석 접근방식 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(트리아지, 활동·대상·패턴·맥락 분석과 분석결과 기록 절차를 세분화한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['2.11.3', '2.9.5', '2.11.5']::text[], ARRAY['DE.AE-02']::text[], 'CSF는 이벤트를 단계적으로 규명하지만 ISMS-P는 상대적으로 포괄적으로 접근해 세부 분석 절차가 부족하다.', 'DE.AE-02 - 잠재적으로 부정적인 이벤트를 분석하여 관련 행위, 진행 과정 및 보안상 의미를 파악해야 한다.', '0a1536fa6d4f0e609d9e5cf2829dbc02aee72e645c8cdb24e1f32f834cce6935') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000031', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000076' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000078', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000076' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000076' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000102', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000076' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000077', '050000000001', 'IEM-E-02', 'enhancement', '사고 선언 기준', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000077', '0.1', 'Information security event management', '사전에 정의된 기준을 충족한 부정적 이벤트가 공식적인 사이버보안 사고로 선언된다.', '대내외 대응체계에 사고 선언기준·판정권자·필요 근거와 협조절차를 정한다. 확인된 사실·합리적 가정·오탐 여부를 검토하여 선언 또는 보류를 결정하고 근거·시각을 기록한다. 사고 선언에 따라 대응·보고를 개시하고 적용되는 법정 통지·신고를 이행한다. 종결 후 원인과 결과를 공유하여 재발방지대책과 선언·대응절차를 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 사고 기준, 오탐 배제, 선언권자, 승인·기록·통보 절차를 명시한다. 3) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 사고 선언 기준 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(사고 기준, 오탐 배제, 선언권자, 승인·기록·통보 절차를 명시한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?
  4) 사고 선언권자·승인·통보 절차와 선언 또는 보류 근거가 기록되는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표. 사고 선언·보류 승인 기록과 관련자 통보 이력.', ARRAY['2.11.1', '2.11.5']::text[], ARRAY['DE.AE-08']::text[], 'ISMS-P 원문만으로 정의된 선언 기준, 오탐 고려, 선언권한과 선언기록 절차까지 확인하기 어렵다.', 'DE.AE-08 - 부정적 이벤트가 사전에 정의된 사고 기준을 충족하면 공식적인 사이버보안 사고로 선언해야 한다.', '69734542aa7d2b62db1675e60638c9201fe52f603f544efc7595f51d90bc3e5a') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000029', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000077' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000077' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000107', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000077' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000078', '050000000001', 'IEM-E-03', 'enhancement', '사고 보고 초기 분류 및 대응 필요성 검증', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000078', '0.1', 'Information security event management', '접수된 사고 보고가 선별·분류되고 실제 사고 여부와 정보의 타당성이 검증된다.', '대내외 협조체계에 따라 경보·신고·외부 통보를 접수하고 사실·중복·관련 자산을 검증한다. 대응 필요성과 초기 심각도를 판단하여 담당자를 배정하고 판단 근거·후속 경로를 기록한다. 신속한 대응·보고 및 필요한 법정 통지·신고를 이행한다. 원인과 처리 결과를 공유하여 재발방지대책과 접수·대응절차를 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 사고 보고 접수 시 심각도·유형별 트리아지 기준과 신고 내용의 사실관계·증거 확인 절차를 마련한다. 3) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 사고 보고 트리아지·유효성 검증 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(사고 보고 접수 시 심각도·유형별 트리아지 기준과 신고 내용의 사실관계·증거 확인 절차를 마련한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['2.11.1', '2.11.5']::text[], ARRAY['RS.MA-02']::text[], '사고 대응체계 수립(2.11.1)과 사고 발생 후 대응·복구(2.11.5)는 있으나, 접수된 사고 보고를 실제로 선별·분류하고 타당성을 검증하는 절차 자체는 명시되어 있지 않다.', 'RS.MA-02 - 접수된 사고 보고를 선별·분류하고 실제 사고 여부와 정보의 타당성을 검증해야 한다.', 'ff892ec26fc8efa78aef1fa8a88e08d25d28d16c8c28fe0a88a236ad02281aba') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000029', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000078' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000078' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000202', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000078' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000079', '050000000001', 'IEM-E-04', 'enhancement', '사고 근절 범위', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000079', '0.1', 'Information security event management', '악성 요소·침해 원인·공격자의 잔존 접근수단이 제거되고 근절 완료 여부가 검증된다.', '최신 보안프로그램과 안전한 패치관리체계를 운영하고 미적용 패치에는 보완대책을 적용한다. 사고 원인과 침해 범위에 따라 악성코드·잔존 접근수단·취약구성을 제거하고 필요한 패치·재설치·자격증명 교체를 수행한다. 잔존 침해와 조치 효과를 재검증하여 복구 절차로 인계한다. 사고 대응·보고와 필요한 법정 통지·신고를 이행하고 원인·결과 공유를 통해 재발방지대책을 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 이벤트·경보·의심행위·침해사고 및 개인정보 유출 등 사고의 탐지·분석·대응에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '보안관제/SOC 및 사고대응 책임자', 'CISO, CPO, IT 운영, 포렌식, 법무, 홍보·고객지원, 인사, 공급자', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 근절 체크리스트, 탈취 계정·지속성·침입경로 제거, 전체 영향자산 취약점 조치를 정의한다. 3) 이벤트 수집·상관분석·트리아지·사고선언·에스컬레이션·조사·통지·복구·재발방지를 플레이북과 사례관리 절차로 운영한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 사고 근절 범위 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(근절 체크리스트, 탈취 계정·지속성·침입경로 제거, 전체 영향자산 취약점 조치를 정의한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?
  4) 근절조치 후 잔존 침해·악성요소·접근수단이 제거되었는지 재검증하는가?', '로그·SIEM 규칙, 경보·티켓, 사고분류·선언 기록, 조사·포렌식 자료, 통지·신고서, 결과보고서·재발방지 조치. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['2.10.9', '2.10.8', '2.11.5']::text[], ARRAY['RS.MI-02']::text[], 'RS.MI-02는 지속성·침입경로 제거와 모든 악용 취약점 완화를 포괄하지만 2.11.5는 피해 복구와 재발방지 중심이다.', 'RS.MI-02 - 악성 요소, 침해 원인 및 공격자의 잔존 접근 수단을 제거하여 사고 상태를 근절해야 한다.', '222580fdc168fcdd9385198bab7df202b78a93d32df9a679403bd76db07d1fa4') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000028', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000079' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000027', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000079' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000033', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000079' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000207', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000079' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000080', '050000000001', 'LCM-E-01', 'enhancement', '법률·규제·계약상 보안 요구사항 관리', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000080', '0.1', 'Legal and compliance', '법률·규제·계약상 사이버보안 요구사항이 식별되고 최신 상태로 관리된다.', '적용되는 정보보호·개인정보보호 법률·규제·계약 요구사항과 책임자를 식별하여 최신 목록을 유지한다. 법적 준수 여부를 연 1회 이상 검토하고 변경·미준수 사항을 조치한다. 정책·시행문서를 정기 검토하고 중대한 변화와 이해관계자 의견을 반영하여 개정 이력을 관리한다. 외부자의 보호 역량을 평가하고 위탁·서비스·개발에 필요한 보안 요구사항을 계약에 반영한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직에 적용되는 법률·규제·계약·인증 요구사항 및 개인정보 처리업무에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '법무·컴플라이언스 / 개인정보보호책임자(CPO)', 'CISO, 각 업무부서, 인사, 구매·계약, IT 운영·개발, 내부감사', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 계약 체결·갱신 시 보안 요구사항을 식별·목록화하고 주기적으로 준수 검토한다. 3) 적용 의무와 변경사항을 식별해 요구사항 등록부에 유지하고 정책·계약·처리 절차에 반영한 뒤 준수 여부를 검토한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 계약상 요구사항 식별·관리 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(계약 체결·갱신 시 보안 요구사항을 식별·목록화하고 주기적으로 준수 검토한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?', '법규·계약 요구사항 목록, 법률검토 의견, 동의·고지 양식, 개인정보 처리대장, 준수점검 결과, 정책 개정·승인 기록. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['1.4.1', '2.1.1', '2.3.2']::text[], ARRAY['GV.OC-03']::text[], '법적·규제 요구사항 관리는 있으나 계약상 요구사항 식별·관리 절차가 없다.', 'GV.OC-03 - 법적·규제·계약상 요구사항이 파악되고 관리됨', '20e9142f1812ac561880b1cc6cf7638f006fbefb09e33738a9686659d68d39ce') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000014', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000080' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000017', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000080' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000043', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000080' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000115', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000080' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000081', '050000000001', 'LCM-L-01', 'local', '개인정보 수집·이용', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000081', '0.1', 'Legal and compliance', '개인정보가 적법한 근거와 유효한 동의에 따라 최소한으로 수집·이용된다.', '개인정보는 적법하고 정당하게 수집·이용하여야 하며, 정보주체의 동의를 근거로 수집하는 경우에는 적법한 방법으로 정보주체의 동의를 받아야 한다. 또한 만 14세 미만 아동의 개인정보를 수집하는 경우에는 그 법정대리인의 동의를 받아야 하며 법정대리인이 동의하였는지를 확인하여야 한다.', '개인정보를 직접 수집·이용하거나 만 14세 미만 아동의 개인정보를 처리하는 업무에 적용한다. 해당하지 않는 경우 개인정보 처리현황과 법적 검토를 근거로 비적용 사유 및 승인자를 기록한다.', '개인정보보호책임자(CPO) / 개인정보보호 담당부서', '서비스·업무부서, 법무, 개발, 고객지원', '1) 개인정보 처리현황과 법적 근거를 식별한다. 2) 다음 인증기준을 정책·업무절차·시스템에 반영한다: 개인정보는 적법하고 정당하게 수집·이용하여야 하며, 정보주체의 동의를 근거로 수집하는 경우에는 적법한 방법으로 정보주체의 동의를 받아야 한다. 또한 만 14세 미만 아동의 개인정보를 수집하는 경우에는 그 법정대리인의 동의를 받아야 하며 법정대리인이 동의하였는지를 확인하여야 한다. 3) 설계·운영 시 다음 확인사항을 검토한다: 개인정보를 수집하는 경우 정보주체 동의, 법령상 의무준수, 계약 체결·이행 등 적법 요건에 따라 수집하고 있는가? / 정보주체에게 개인정보 수집 동의를 받는 경우 동의방법 및 시점은 적절하게 되어 있는가? 4) 동의·통지·처리·제공·파기 등 이행 기록을 보관하고 법령·서비스 변경 시 재검토한다.', '1) 개인정보를 수집하는 경우 정보주체 동의, 법령상 의무준수, 계약 체결·이행 등 적법 요건에 따라 수집하고 있는가?
  2) 정보주체에게 개인정보 수집 동의를 받는 경우 동의방법 및 시점은 적절하게 되어 있는가?
  3) 정보주체에게 개인정보 수집 동의를 받는 경우 관련 내용을 명확하게 고지하고 법령에서 정한 중요한 내용에 대해 알아보기 쉽게 표시하고 있는가?
  4) 만 14세 미만 아동의 개인정보에 대해 수집·이용·제공 등의 동의를 받는 경우 법정대리인에게 필요한 사항에 대하여 고지하고 동의를 받고 있는가?', '처리근거 검토표, 동의·고지 화면/문서, 법정대리인 동의·확인 기록, 개인정보 처리방침, 동의 이력', ARRAY['3.1.1']::text[], ARRAY[]::text[], NULL, NULL, 'a8419c5e569f44b9a1f0364d16e01fd5dee94143966ba3aea95110010fb9d1d8') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000081', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000081' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000082', '050000000001', 'LCM-L-02', 'local', '주민등록번호 처리 제한', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000082', '0.1', 'Legal and compliance', '주민등록번호 처리를 법적 허용 범위로 제한하고 온라인 대체수단을 제공한다.', '주민등록번호는 법적 근거가 있는 경우를 제외하고는 수집·이용 등 처리할 수 없으며, 주민등록번호의 처리가 허용된 경우라 하더라도 인터넷 홈페이지 등에서 대체수단을 제공하여야 한다.', '주민등록번호를 수집·이용·보관하거나 온라인 본인확인을 수행하는 경우에 적용한다. 해당하지 않는 경우 개인정보 처리현황과 법적 검토를 근거로 비적용 사유 및 승인자를 기록한다.', '개인정보보호책임자(CPO) / 개인정보보호 담당부서', '법무, 서비스 기획, 개발, 정보보호', '1) 개인정보 처리현황과 법적 근거를 식별한다. 2) 다음 인증기준을 정책·업무절차·시스템에 반영한다: 주민등록번호는 법적 근거가 있는 경우를 제외하고는 수집·이용 등 처리할 수 없으며, 주민등록번호의 처리가 허용된 경우라 하더라도 인터넷 홈페이지 등에서 대체수단을 제공하여야 한다. 3) 설계·운영 시 다음 확인사항을 검토한다: 주민등록번호는 명확한 법적 근거가 있는 경우에만 처리하고 있는가? / 주민등록번호의 수집 근거가 되는 법조항을 구체적으로 식별하고 있는가? 4) 동의·통지·처리·제공·파기 등 이행 기록을 보관하고 법령·서비스 변경 시 재검토한다.', '1) 주민등록번호는 명확한 법적 근거가 있는 경우에만 처리하고 있는가?
  2) 주민등록번호의 수집 근거가 되는 법조항을 구체적으로 식별하고 있는가?
  3) 법적 근거에 따라 주민등록번호를 처리하는 경우에도 정보주체가 인터넷 홈페이지를 통하여 회원으로 가입하는 단계에서는 주민등록번호를 사용하지 아니하고도 회원으로 가입할 수 있는 방법을 제공하고 있는가?', '법적 근거 검토서, 주민등록번호 처리 목록, 대체 인증수단 화면·시험 결과, 접근·암호화 설정', ARRAY['3.1.3']::text[], ARRAY[]::text[], NULL, NULL, '5b5952ab806febae98946298b9ccceadccc4bd7aa1a9e8b8f8551108eb845841') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000083', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000082' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000083', '050000000001', 'LCM-L-03', 'local', '개인정보 간접수집', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000083', '0.1', 'Legal and compliance', '간접 수집 개인정보의 적법성·최소수집·출처 통지를 보장한다.', '정보주체 이외로부터 개인정보를 수집하거나 제3자로부터 제공받는 경우에는 업무에 필요한 최소한의 개인정보를 수집하거나 제공받아야 하며, 법령에 근거하거나 정보주체의 요구가 있으면 개인정보의 수집 출처, 처리목적, 처리정지의 요구권리를 알려야 한다.', '제3자·공개 매체·자동수집장치 등을 통해 정보주체 이외로부터 개인정보를 수집하는 경우에 적용한다. 해당하지 않는 경우 개인정보 처리현황과 법적 검토를 근거로 비적용 사유 및 승인자를 기록한다.', '개인정보보호책임자(CPO) / 개인정보보호 담당부서', '구매·계약, 서비스 기획, 법무, 개발, 업무부서', '1) 개인정보 처리현황과 법적 근거를 식별한다. 2) 다음 인증기준을 정책·업무절차·시스템에 반영한다: 정보주체 이외로부터 개인정보를 수집하거나 제3자로부터 제공받는 경우에는 업무에 필요한 최소한의 개인정보를 수집하거나 제공받아야 하며, 법령에 근거하거나 정보주체의 요구가 있으면 개인정보의 수집 출처, 처리목적, 처리정지의 요구권리를 알려야 한다. 3) 설계·운영 시 다음 확인사항을 검토한다: 정보주체 이외의 제3자로부터 개인정보를 제공받는 경우 개인정보 수집에 대한 동의획득 책임이 개인정보를 제공하는 자에게 있음을 계약을 통하여 명시하고 있는가? / 공개된 매체 및 장소에서 개인정보를 수집하는 경우 정보주체의 공개 목적·범위 및 사회 통념상 동의 의사가 있다고 인정되는 범위 내에서만 수집·이용하고 있는가? 4) 동의·통지·처리·제공·파기 등 이행 기록을 보관하고 법령·서비스 변경 시 재검토한다.', '1) 정보주체 이외의 제3자로부터 개인정보를 제공받는 경우 개인정보 수집에 대한 동의획득 책임이 개인정보를 제공하는 자에게 있음을 계약을 통하여 명시하고 있는가?
  2) 공개된 매체 및 장소에서 개인정보를 수집하는 경우 정보주체의 공개 목적·범위 및 사회 통념상 동의 의사가 있다고 인정되는 범위 내에서만 수집·이용하고 있는가?
  3) 서비스 계약 이행을 위해 필요한 경우로서, 서비스 제공 과정에서 자동수집장치 등에 의하여 수집·생성하는 개인정보의 경우에도 최소수집 원칙을 적용하고 있는가?
  4) 정보주체 이외로부터 수집하는 개인정보에 대해 정보주체의 요구가 있는 경우 즉시 필요한 사항을 정보주체에게 알리고 있는가?', '제공계약·적법성 확인서, 간접수집 목록, 출처·처리목적 통지 기록, 자동수집 설정, 통지 이력', ARRAY['3.1.5']::text[], ARRAY[]::text[], NULL, NULL, 'e542aa101ccdb05c54cc738114bf212340e04ccb7bec036eb9a80248ca81e05c') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000085', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000083' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000084', '050000000001', 'LCM-L-04', 'local', '마케팅 목적의 개인정보 수집·이용', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000084', '0.1', 'Legal and compliance', '마케팅 목적 개인정보 수집·이용 동의와 광고성 정보 전송 동의가 구분되어 수집되고 정보주체가 각각 쉽게 철회할 수 있다.', '재화나 서비스의 홍보, 판매 권유, 광고성 정보전송 등 마케팅 목적으로 개인정보를 수집· 이용하는 경우 그 목적을 정보주체가 명확하게 인지할 수 있도록 고지하고 동의를 받아야 한다. 마케팅 목적 동의와 광고성 정보 전송 동의를 별도로 받고 각 동의의 철회 방법과 처리기한을 명확히 안내한다.', '홍보·판매권유·맞춤형 광고 또는 영리 목적 광고성 정보를 전송하는 경우에 적용한다. 해당하지 않는 경우 개인정보 처리현황과 법적 검토를 근거로 비적용 사유 및 승인자를 기록한다.', '개인정보보호책임자(CPO) / 개인정보보호 담당부서', '마케팅, 서비스 기획, 법무, 개발, 고객지원', '1) 개인정보 처리현황과 법적 근거를 식별한다. 2) 다음 인증기준을 정책·업무절차·시스템에 반영한다: 재화나 서비스의 홍보, 판매 권유, 광고성 정보전송 등 마케팅 목적으로 개인정보를 수집· 이용하는 경우 그 목적을 정보주체가 명확하게 인지할 수 있도록 고지하고 동의를 받아야 한다. 3) 설계·운영 시 다음 확인사항을 검토한다: 정보주체에게 재화나 서비스를 홍보하거나 판매를 권유하기 위하여 개인정보 처리에 대한 동의를 받는 경우 정보주체가 이를 명확하게 인지할 수 있도록 알리고 별도의 동의를 받고 있는가? / 전자적 전송매체를 이용하여 영리목적의 광고성 정보를 전송하는 경우 수신자의 명시적인 사전 동의를 받고 있으며, 2년마다 정기적으로 수신자의 수신동의 여부를 확인하고 있는가? 4) 동의·통지·처리·제공·파기 등 이행 기록을 보관하고 법령·서비스 변경 시 재검토한다.', '1) 정보주체에게 재화나 서비스를 홍보하거나 판매를 권유하기 위하여 개인정보 처리에 대한 동의를 받는 경우 정보주체가 이를 명확하게 인지할 수 있도록 알리고 별도의 동의를 받고 있는가?
  2) 전자적 전송매체를 이용하여 영리목적의 광고성 정보를 전송하는 경우 수신자의 명시적인 사전 동의를 받고 있으며, 2년마다 정기적으로 수신자의 수신동의 여부를 확인하고 있는가?
  3) 전자적 전송매체를 이용한 영리목적의 광고성 정보 전송에 대하여 수신자가 수신거부의사를 표시하거나 사전 동의를 철회한 경우 영리목적의 광고성 정보 전송을 중단하도록 하고 있는가?
  4) 영리목적의 광고성 정보를 전송하는 경우 전송자의 명칭, 수신거부 방법 등을 구체적으로 밝히고 있으며, 야간시간에는 전송하지 않도록 하고 있는가?
  5) 마케팅 목적 동의와 광고성 정보 전송 동의를 구분하여 받고 각각의 철회 요청을 처리하는가?', '마케팅 별도 동의 화면·이력, 수신동의 확인 기록, 수신거부·철회 처리 로그, 광고 문안·발송대장 동의 유형별 화면·문구, 철회 채널, 수신거부 및 처리 이력.', ARRAY['3.1.7']::text[], ARRAY[]::text[], NULL, NULL, '0ed1133656f337b5e81f43e403126e8fabadcf5ae03832d17bfd2a10ecac4ba0') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000087', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000084' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000085', '050000000001', 'LCM-L-05', 'local', '개인정보 목적 외 이용 및 제공', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000085', '0.1', 'Legal and compliance', '개인정보 이용·제공을 수집 목적과 법적 근거 범위로 제한하고 목적 외 처리 시 추가 요건을 이행한다.', '개인정보는 수집 시의 정보주체에게 고지·동의를 받은 목적 또는 법령에 근거한 범위 내에서만 이용 또는 제공하여야 하며, 이를 초과하여 이용·제공하려는 때에는 정보주체의 추가 동의를 받거나 관계 법령에 따른 적법한 경우인지 확인하고 적절한 보호대책을 수립·이행하여야 한다.', '개인정보를 최초 목적 외로 이용하거나 제3자에게 제공할 가능성이 있는 모든 처리업무에 적용한다. 해당하지 않는 경우 개인정보 처리현황과 법적 검토를 근거로 비적용 사유 및 승인자를 기록한다.', '개인정보보호책임자(CPO) / 개인정보보호 담당부서', '업무부서, 법무, 개인정보보호, 데이터 담당, 공공기관 공개 담당', '1) 개인정보 처리현황과 법적 근거를 식별한다. 2) 다음 인증기준을 정책·업무절차·시스템에 반영한다: 개인정보는 수집 시의 정보주체에게 고지·동의를 받은 목적 또는 법령에 근거한 범위 내에서만 이용 또는 제공하여야 하며, 이를 초과하여 이용·제공하려는 때에는 정보주체의 추가 동의를 받거나 관계 법령에 따른 적법한 경우인지 확인하고 적절한 보호대책을 수립·이행하여야 한다. 3) 설계·운영 시 다음 확인사항을 검토한다: 개인정보는 최초 수집 시 정보주체로부터 동의받은 목적 또는 법령에 근거한 범위 내에서만 이용·제공하고 있는가? / 개인정보처리자로부터 개인정보를 제공받은 경우 제공받은 목적의 범위 내에서만 이용·제공하고 있는가? 4) 동의·통지·처리·제공·파기 등 이행 기록을 보관하고 법령·서비스 변경 시 재검토한다.', '1) 개인정보는 최초 수집 시 정보주체로부터 동의받은 목적 또는 법령에 근거한 범위 내에서만 이용·제공하고 있는가?
  2) 개인정보처리자로부터 개인정보를 제공받은 경우 제공받은 목적의 범위 내에서만 이용·제공하고 있는가?
  3) 개인정보를 수집 목적 또는 개인정보처리자로부터 제공받은 목적의 범위를 초과하여 이용하거나 제공하는 경우 정보주체에게 별도의 동의를 받거나 법적 근거가 있는 경우로 제한하고 있는가?
  4) 개인정보를 목적 외의 용도로 제3자에게 제공하는 경우 제공받는 자에게 이용목적· 방법 등을 제한하거나 안전성 확보를 위하여 필요한 조치를 마련하도록 요청하고 있는가?', '목적-이용·제공 매핑표, 추가 동의·법적 근거 검토, 목적 외 이용·제공대장, 수령자 보호조치 요청·확인', ARRAY['3.2.4']::text[], ARRAY[]::text[], NULL, NULL, '1c50ecbf4513914f0a6b99da657c5176008cc5eea31f5b05536595caa29ecca2') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000091', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000085' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000086', '050000000001', 'LCM-L-06', 'local', '정보주체 권리보장', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000086', '0.1', 'Legal and compliance', '정보주체가 개인정보에 관한 권리를 쉽고 적시에 행사할 수 있다.', '정보주체가 개인정보의 열람, 정정 ·삭제, 처리정지, 이의제기, 동의철회 등 요구를 수집 방법·절차보다 쉽게 할 수 있도록 권리행사 방법 및 절차를 수립 ·이행하고, 정보주체의 요구를 받은 경우 지체 없이 처리하고 관련 기록을 남겨야 한다. 또한 정보주체의 사생활 침해, 명예훼손 등 타인의 권리를 침해하는 정보가 유통되지 않도록 삭제요청, 임시조치 등의 기준을 수립·이행하여야 한다.', '개인정보를 처리하여 정보주체의 권리행사 요청을 받을 수 있는 모든 업무에 적용한다. 해당하지 않는 경우 개인정보 처리현황과 법적 검토를 근거로 비적용 사유 및 승인자를 기록한다.', '개인정보보호책임자(CPO) / 개인정보보호 담당부서', '고객지원, 법무, 업무부서, IT 운영·개발, 기록관리', '1) 개인정보 처리현황과 법적 근거를 식별한다. 2) 다음 인증기준을 정책·업무절차·시스템에 반영한다: 정보주체가 개인정보의 열람, 정정 ·삭제, 처리정지, 이의제기, 동의철회 등 요구를 수집 방법·절차보다 쉽게 할 수 있도록 권리행사 방법 및 절차를 수립 ·이행하고, 정보주체의 요구를 받은 경우 지체 없이 처리하고 관련 기록을 남겨야 한다. 또한 정보주체의 사생활 침해, 명예훼손 등 타인의 권리를 침해하는 정보가 유통되지 않도록 삭제요청, 임시조치 등의 기준을 수립·이행하여야 한다. 3) 설계·운영 시 다음 확인사항을 검토한다: 정보주체 또는 그 대리인이 개인정보에 대한 열람, 정정·삭제, 처리정지 및 동의 철회 등(이하 ''열람등요구''라 함)을 개인정보 수집방법·절차보다 어렵지 아니하도록 권리 행사 방법 및 절차를 마련하여 공개하고 있는가? / 정보주체 또는 그 대리인이 개인정보 열람등요구를 하는 경우 기간 내에 열람등요구에 따른 필요한 조치를 하고 있는가? 4) 동의·통지·처리·제공·파기 등 이행 기록을 보관하고 법령·서비스 변경 시 재검토한다.', '1) 정보주체 또는 그 대리인이 개인정보에 대한 열람, 정정·삭제, 처리정지 및 동의 철회 등(이하 ''열람등요구''라 함)을 개인정보 수집방법·절차보다 어렵지 아니하도록 권리 행사 방법 및 절차를 마련하여 공개하고 있는가?
  2) 정보주체 또는 그 대리인이 개인정보 열람등요구를 하는 경우 기간 내에 열람등요구에 따른 필요한 조치를 하고 있는가?
  3) 정보주체 또는 그 대리인이 개인정보 수집·이용·제공 등의 동의를 철회하는 경우 지체 없이 수집된 개인정보를 파기하는 등 필요한 조치를 취하고 있는가?
  4) 정보주체의 열람등요구에 대한 조치에 불복이 있는 경우 이의를 제기할 수 있도록 필요한 절차를 마련하여 안내하고 있는가?
  5) 권리요청 접수방법·법정 처리기한·결과통지 절차가 정의되고 준수되는가?', '권리행사 절차·공개문, 접수대장, 본인확인, 처리·거절 통지, 기한 모니터링, 삭제·정정·철회 이행 기록 권리요청 접수대장, 처리기한 관리, 결과통지와 지연 사유 기록.', ARRAY['3.5.2']::text[], ARRAY[]::text[], NULL, NULL, 'f050dd52324470061341f6c4c605cdb37f02dca1f1f2ab9cbdac727e7947971d') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000100', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000086' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000087', '050000000001', 'LCM-L-07', 'local', '정보주체에 대한 통지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000087', '0.1', 'Legal and compliance', '개인정보 처리 관련 통지가 대상·조건·주기·방법에 따라 적시에 제공되고 이력이 보존된다.', '개인정보의 이용·제공 내역 등 정보주체에게 통지하여야 할 사항을 파악하여 그 내용을 주기적으로 통지하여야 한다.', '법령상 개인정보 이용·제공 내역의 정기 통지 의무가 적용되는 경우에 적용한다. 해당하지 않는 경우 개인정보 처리현황과 법적 검토를 근거로 비적용 사유 및 승인자를 기록한다.', '개인정보보호책임자(CPO) / 개인정보보호 담당부서', '고객지원, 법무, 데이터·시스템 운영, 업무부서', '1) 개인정보 처리현황과 법적 근거를 식별한다. 2) 다음 인증기준을 정책·업무절차·시스템에 반영한다: 개인정보의 이용·제공 내역 등 정보주체에게 통지하여야 할 사항을 파악하여 그 내용을 주기적으로 통지하여야 한다. 3) 설계·운영 시 다음 확인사항을 검토한다: 법적 의무 대상자에 해당하는 경우 개인정보 이용·제공 내역 또는 그 내역을 확인할 수 있는 정보시스템에 접속하는 방법을 정보주체에게 주기적으로 통지하고 있는가? / 개인정보 이용·제공 내역 통지 항목은 법적 요구항목을 모두 포함하고 있는가? 4) 동의·통지·처리·제공·파기 등 이행 기록을 보관하고 법령·서비스 변경 시 재검토한다.', '1) 법적 의무 대상자에 해당하는 경우 개인정보 이용·제공 내역 또는 그 내역을 확인할 수 있는 정보시스템에 접속하는 방법을 정보주체에게 주기적으로 통지하고 있는가?
  2) 개인정보 이용·제공 내역 통지 항목은 법적 요구항목을 모두 포함하고 있는가?
  3) 통지 대상·발생조건·주기·방법과 정정·재통지 절차가 정의되어 있는가?', '통지 대상·주기 판정, 이용·제공 내역 추출 결과, 통지문, 발송·도달 기록, 오류·민원 처리 기록 통지 대상 목록, 발송·수신·정정 이력과 보관기간 기준.', ARRAY['3.5.3']::text[], ARRAY[]::text[], NULL, NULL, 'a0d60b01213d8a7e55fd71f6c8f8b88ff24ead3374769edec9762e089cece132') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000101', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000087' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000088', '050000000001', 'LCM-L-08', 'local', '개인정보 제3자 제공', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000088', '0.1', 'Legal and compliance', '개인정보 제3자 제공의 적법성과 제공 과정의 안전성을 보장한다.', '개인정보를 제3자에게 제공하는 경우 법적 근거에 의하거나 정보주체의 동의를 받아야 하며, 제3자에게 개인정보의 접근을 허용하는 등 제공 과정에서 개인정보를 안전하게 보호하기 위한 보호대책을 수립·이행하여야 한다.', '개인정보를 독립된 제3자에게 제공하거나 제3자의 접근을 허용하는 경우에 적용한다. 해당하지 않는 경우 개인정보 처리현황과 법적 검토를 근거로 비적용 사유 및 승인자를 기록한다.', '개인정보보호책임자(CPO) / 개인정보보호 담당부서', '법무, 구매·계약, 업무부서, 정보보호, 데이터 담당', '1) 개인정보 처리현황과 법적 근거를 식별한다. 2) 다음 인증기준을 정책·업무절차·시스템에 반영한다: 개인정보를 제3자에게 제공하는 경우 법적 근거에 의하거나 정보주체의 동의를 받아야 하며, 제3자에게 개인정보의 접근을 허용하는 등 제공 과정에서 개인정보를 안전하게 보호하기 위한 보호대책을 수립·이행하여야 한다. 3) 설계·운영 시 다음 확인사항을 검토한다: 개인정보를 제3자에게 제공하는 경우 정보주체 동의, 법령상 의무준수 등 적법 요건을 명확히 식별하고 이를 준수하고 있는가? / 정보주체에게 개인정보 제3자 제공 동의를 받는 경우 관련 사항을 명확하게 고지하고 다른 동의사항과 구분하여 적법하게 동의를 받고 있는가? 4) 동의·통지·처리·제공·파기 등 이행 기록을 보관하고 법령·서비스 변경 시 재검토한다.', '1) 개인정보를 제3자에게 제공하는 경우 정보주체 동의, 법령상 의무준수 등 적법 요건을 명확히 식별하고 이를 준수하고 있는가?
  2) 정보주체에게 개인정보 제3자 제공 동의를 받는 경우 관련 사항을 명확하게 고지하고 다른 동의사항과 구분하여 적법하게 동의를 받고 있는가?
  3) 정보주체에게 개인정보 제3자 제공 동의를 받는 경우 관련 내용을 명확하게 고지하고 법령에서 정한 중요한 내용에 대해 명확히 표시하여 알아보기 쉽게 하고 있는가?
  4) 개인정보를 제3자에게 제공하는 경우 제공 목적에 맞는 최소한의 개인정보 항목으로 제한하고 있는가?', '제3자 제공 동의·고지, 제공대장, 제공 계약·보안조항, 전송·접근통제 기록, 수령자 점검 결과', ARRAY['3.3.1']::text[], ARRAY[]::text[], NULL, NULL, '327a2a35e659f815dad5989db48e1ef95c2b7d8a3194184cec05a27534df88f8') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000093', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000088' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000089', '050000000001', 'LCM-L-09', 'local', '개인정보 국외이전', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000089', '0.1', 'Legal and compliance', '개인정보 국외이전의 적법한 근거·투명성·계약상 보호조치를 확보한다.', '개인정보를 국외로 이전하는 경우 국외 이전에 대한 동의, 관련 사항에 대한 공개 등 적절한 보호조치를 수립·이행하여야 한다.', '개인정보를 국외로 제공·처리위탁·보관하거나 해외 사업자가 접근하는 경우에 적용한다. 해당하지 않는 경우 개인정보 처리현황과 법적 검토를 근거로 비적용 사유 및 승인자를 기록한다.', '개인정보보호책임자(CPO) / 개인정보보호 담당부서', '법무, 구매·계약, 클라우드·IT 운영, 서비스 기획, 정보보호', '1) 개인정보 처리현황과 법적 근거를 식별한다. 2) 다음 인증기준을 정책·업무절차·시스템에 반영한다: 개인정보를 국외로 이전하는 경우 국외 이전에 대한 동의, 관련 사항에 대한 공개 등 적절한 보호조치를 수립·이행하여야 한다. 3) 설계·운영 시 다음 확인사항을 검토한다: 개인정보를 국외로 이전하는 경우 정보주체에게 국외 이전에 관한 고지 사항을 모두 알리고 별도 동의를 받거나, 인증 또는 인정 등 적법 요건을 준수하고 있는가? / 정보주체와의 계약의 체결 및 이행을 위한 개인정보의 국외 처리위탁·보관에 대해 정보주체에게 알리는 경우 필요한 사항을 모두 포함하여 적절한 방법으로 알리고 있는가? 4) 동의·통지·처리·제공·파기 등 이행 기록을 보관하고 법령·서비스 변경 시 재검토한다.', '1) 개인정보를 국외로 이전하는 경우 정보주체에게 국외 이전에 관한 고지 사항을 모두 알리고 별도 동의를 받거나, 인증 또는 인정 등 적법 요건을 준수하고 있는가?
  2) 정보주체와의 계약의 체결 및 이행을 위한 개인정보의 국외 처리위탁·보관에 대해 정보주체에게 알리는 경우 필요한 사항을 모두 포함하여 적절한 방법으로 알리고 있는가?
  3) 개인정보 보호 관련 법령 준수 및 개인정보 보호 등에 관한 사항을 포함하여 국외 이전에 관한 계약을 체결하고 있는가?
  4) 개인정보를 국외로 이전하는 경우 개인정보 보호를 위하여 필요한 조치를 취하고 있는가?', '국외이전 현황·국가·수령자 목록, 동의·고지, 적법성 검토, 국외이전 계약, 보호조치·재위탁 점검', ARRAY['3.3.4']::text[], ARRAY[]::text[], NULL, NULL, '142b3ce9deb9423e1e52a09db1edf592c8c287bb92c1ce32d765dc4c9e2b27a0') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000096', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000089' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000090', '050000000001', 'PHY-C-01', 'common', '물리적 환경의 이상과 비인가 행위에 대한 적시 탐지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000090', '0.1', 'Physical security', '침입·시설 이상 등 물리적 환경의 부정적 이벤트가 적시에 탐지된다.', '조직은 다음을 운영 목표로 정한다: 물리적 환경의 이상과 비인가 행위에 대한 적시 탐지. 이를 위해 2.4.2 출입통제, 2.4.4 보호설비 운영에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 DE.CM-02 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 정보·정보시스템·영상정보처리기기가 위치하거나 처리되는 사무실·전산실·보호구역에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '시설·물리보안 책임자', '정보보호, IT 운영, 개인정보보호, 인사, 안전관리, 외주·방문자 관리', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 보호구역을 지정하고 출입·반출입·환경설비·영상정보처리기기 운영기준을 위험에 따라 적용·점검한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 보호구역은 인가된 사람만이 출입하도록 통제하고 책임추적성을 확보할 수 있도록 출입 및 접근 이력을 주기적으로 검토하여야 한다. / 보호구역에 위치한 정보시스템의 중요도 및 특성에 따라 온·습도 조절, 화재감지, 소화설비, 누수감지, UPS, 비상발전기, 이중전원선 등의 보호설비를 갖추고 운영절차를 수립· 운영하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 보호구역은 출입절차에 따라 출입이 허가된 자만 출입하도록 통제하고 있는가?
  2) 각 보호구역에 대한 내·외부자 출입기록을 일정기간 보존하고 출입기록 및 출입권한을 주기적으로 검토하고 있는가?
  3) 각 보호구역의 중요도 및 특성에 따라 화재, 수해, 전력 이상 등 인재 및 자연재해 등에 대비하여 필요한 설비를 갖추고 운영절차를 수립하여 운영하고 있는가?
  4) 물리적 환경의 이상과 비인가 행위에 대한 적시 탐지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '보호구역 지정도, 출입권한·출입로그, 방문자·반출입 기록, CCTV 운영기록, 설비점검·장애대응 기록. ISMS-P 2.4.2, 2.4.4 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.4.2', '2.4.4']::text[], ARRAY['DE.CM-02']::text[], NULL, NULL, 'a96264e0d0cfe2964758c14ab1c57ba4809094e9cce8a362065aba585119b75e') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000047', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000090' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000049', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000090' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000109', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000090' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000091', '050000000001', 'PHY-C-02', 'common', '위험 기반 물리적 접근 통제를 통한 자산의 비인가 접촉 방지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000091', '0.1', 'Physical security', '자산에 대한 물리적 접근이 위험 수준에 따라 허용·통제·모니터링된다.', '조직은 다음을 운영 목표로 정한다: 위험 기반 물리적 접근 통제를 통한 자산의 비인가 접촉 방지. 이를 위해 2.4.2 출입통제, 2.4.1 보호구역 지정, 2.4.5 보호구역 내 작업, 2.4.6 반출입 기기 통제, 2.4.7 업무환경 보안에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 PR.AA-06 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 정보·정보시스템·영상정보처리기기가 위치하거나 처리되는 사무실·전산실·보호구역에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '시설·물리보안 책임자', '정보보호, IT 운영, 개인정보보호, 인사, 안전관리, 외주·방문자 관리', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 보호구역을 지정하고 출입·반출입·환경설비·영상정보처리기기 운영기준을 위험에 따라 적용·점검한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 보호구역은 인가된 사람만이 출입하도록 통제하고 책임추적성을 확보할 수 있도록 출입 및 접근 이력을 주기적으로 검토하여야 한다. / 물리적·환경적 위협으로부터 개인정보 및 중요정보, 문서, 저장매체, 주요 설비 및 시스템 등을 보호하기 위하여 통제구역·제한구역·접견구역 등 물리적 보호구역을 지정하고 구역별 보호대책을 수립·이행하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 보호구역은 출입절차에 따라 출입이 허가된 자만 출입하도록 통제하고 있는가?
  2) 각 보호구역에 대한 내·외부자 출입기록을 일정기간 보존하고 출입기록 및 출입권한을 주기적으로 검토하고 있는가?
  3) 물리적·환경적 위협으로부터 개인정보 및 중요정보, 문서, 저장매체, 주요 설비 및 시스템 등을 보호하기 위하여 통제구역, 제한구역, 접견구역 등 물리적 보호구역 지정기준을 마련하고 있는가?
  4) 위험 기반 물리적 접근 통제를 통한 자산의 비인가 접촉 방지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '보호구역 지정도, 출입권한·출입로그, 방문자·반출입 기록, CCTV 운영기록, 설비점검·장애대응 기록. ISMS-P 2.4.2, 2.4.1, 2.4.5, 2.4.6, 2.4.7 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.4.2', '2.4.1', '2.4.5', '2.4.6', '2.4.7']::text[], ARRAY['PR.AA-06']::text[], NULL, NULL, 'e08f62c86e16df9b7c1926b0b67e8dd3313a41c0699b47264cf188b1cad36ed3') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000047', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000091' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000046', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000091' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000050', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000091' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000051', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000091' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000052', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000091' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000170', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000091' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000092', '050000000001', 'PHY-C-03', 'common', '환경적 위협으로 인한 기술 자산의 손상과 서비스 중단 방지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000092', '0.1', 'Physical security', '기술 자산이 화재·침수·온습도·전력 이상 등 환경적 위협으로부터 보호된다.', '조직은 다음을 운영 목표로 정한다: 환경적 위협으로 인한 기술 자산의 손상과 서비스 중단 방지. 이를 위해 2.4.4 보호설비 운영, 2.4.3 정보시스템 보호에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 PR.IR-02 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 정보·정보시스템·영상정보처리기기가 위치하거나 처리되는 사무실·전산실·보호구역에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '시설·물리보안 책임자', '정보보호, IT 운영, 개인정보보호, 인사, 안전관리, 외주·방문자 관리', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 보호구역을 지정하고 출입·반출입·환경설비·영상정보처리기기 운영기준을 위험에 따라 적용·점검한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 보호구역에 위치한 정보시스템의 중요도 및 특성에 따라 온·습도 조절, 화재감지, 소화설비, 누수감지, UPS, 비상발전기, 이중전원선 등의 보호설비를 갖추고 운영절차를 수립· 운영하여야 한다. / 정보시스템은 환경적 위협과 유해요소, 비인가 접근 가능성을 감소시킬 수 있도록 중요도와 특성을 고려하여 배치하고, 통신 및 전력 케이블이 손상을 입지 않도록 보호하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 각 보호구역의 중요도 및 특성에 따라 화재, 수해, 전력 이상 등 인재 및 자연재해 등에 대비하여 필요한 설비를 갖추고 운영절차를 수립하여 운영하고 있는가?
  2) 외부 집적정보통신시설(IDC)에 위탁 운영하는 경우 물리적 보호에 필요한 요구사항을 계약서에 반영하고 운영상태를 주기적으로 검토하고 있는가?
  3) 정보시스템의 중요도, 용도, 특성 등을 고려하여 배치 장소를 분리하고 있는가?
  4) 환경적 위협으로 인한 기술 자산의 손상과 서비스 중단 방지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
  5) 환경설비와 보호장치의 정상 동작을 주기적으로 시험·점검하고 이상 시 조치하는가?', '보호구역 지정도, 출입권한·출입로그, 방문자·반출입 기록, CCTV 운영기록, 설비점검·장애대응 기록. ISMS-P 2.4.4, 2.4.3 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.4.4', '2.4.3']::text[], ARRAY['PR.IR-02']::text[], NULL, NULL, 'df0093f08e6c05e46975a23ecd29e46f12f5a3d2b254d3944b663337d207e539') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000049', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000092' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000048', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000092' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000178', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000092' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000093', '050000000001', 'PHY-L-01', 'local', '영상정보처리기기 설치·운영', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000093', '0.1', 'Physical security', '영상정보처리기기의 설치·운영을 법적 허용 목적에 한정하고 촬영정보를 안전하게 보호한다.', '고정형 영상정보처리기기를 공개된 장소에 설치·운영하거나 이동형 영상정보처리기기를 공개된 장소에서 업무를 목적으로 운영하는 경우 설치 목적 및 위치에 따라 법적 요구사항을 준수하고, 적절한 보호대책을 수립·이행하여야 한다.', '공개된 장소의 고정형 영상정보처리기기 또는 업무 목적 이동형 영상정보처리기기를 운영하는 경우에 적용한다. 해당하지 않는 경우 개인정보 처리현황과 법적 검토를 근거로 비적용 사유 및 승인자를 기록한다.', '개인정보보호책임자(CPO) / 개인정보보호 담당부서', '시설·물리보안, 법무, 정보보호, 인사, 영상정보 접근부서', '1) 개인정보 처리현황과 법적 근거를 식별한다. 2) 다음 인증기준을 정책·업무절차·시스템에 반영한다: 고정형 영상정보처리기기를 공개된 장소에 설치·운영하거나 이동형 영상정보처리기기를 공개된 장소에서 업무를 목적으로 운영하는 경우 설치 목적 및 위치에 따라 법적 요구사항을 준수하고, 적절한 보호대책을 수립·이행하여야 한다. 3) 설계·운영 시 다음 확인사항을 검토한다: 공개된 장소에 고정형 영상정보처리기기를 설치·운영할 경우 법적 허용 요건에 해당하는지를 검토하고 있는가? / 공공기관 등이 공개된 장소에 고정형 영상정보처리기기를 설치·운영하려는 경우 공청회·설명회 개최 등의 법령에 따른 절차를 거쳐 관계 전문가 및 이해관계자의 의견을 수렴하고 있는가? 4) 동의·통지·처리·제공·파기 등 이행 기록을 보관하고 법령·서비스 변경 시 재검토한다.', '1) 공개된 장소에 고정형 영상정보처리기기를 설치·운영할 경우 법적 허용 요건에 해당하는지를 검토하고 있는가?
  2) 공공기관 등이 공개된 장소에 고정형 영상정보처리기기를 설치·운영하려는 경우 공청회·설명회 개최 등의 법령에 따른 절차를 거쳐 관계 전문가 및 이해관계자의 의견을 수렴하고 있는가?
  3) 고정형 영상정보처리기기 설치·운영 시 정보주체가 쉽게 인식할 수 있도록 안내판 설치 등 필요한 조치를 하고 있는가?
  4) 업무를 목적으로 공개된 장소에서 이동형 영상정보처리기기를 운영하는 경우 법적 허용 요건에 해당하는지를 검토하고 있는가?
  5) 영상정보의 보관기간·접근권한·열람기록·반출 및 파기 기준이 정의·이행되는가?', '설치 근거·의견수렴 기록, 안내판, 운영·관리 방침, 촬영범위 도면, 접근·열람·제공·파기 기록, 점검표 영상정보 접근권한표, 열람·제공·반출 기록, 보관기간 설정과 파기대장.', ARRAY['3.1.6']::text[], ARRAY[]::text[], NULL, NULL, '2cbdbe0a4cf6d9c659d34759a896e63b33120f34099bc8043b16ea130b030b03') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000086', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000093' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000094', '050000000001', 'APP-E-01', 'enhancement', 'SDLC 전 과정 보안 통합·성과관리', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000094', '0.1', 'Application security', '안전한 소프트웨어 개발 활동이 SDLC 전 과정에 통합되고 이행과 효과가 지속적으로 관리된다.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: SDLC 성과관리. 보안검토율·시험률·취약점 조치율, SAST·DAST·SCA 추적, 경영 검토와 개선 루프를 운영한다.', 'NIST Organizational Profile의 적용 범위에 포함된 신규 개발·도입·변경되는 응용프로그램, API, 웹·모바일 서비스 및 소프트웨어 구성요소에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '개발/애플리케이션 보안 책임자', '서비스 소유자, 정보보호, 개인정보보호, QA, IT 운영, 구매·공급자', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 보안검토율·시험률·취약점 조치율, SAST·DAST·SCA 추적, 경영 검토와 개선 루프를 운영한다. 3) 개발수명주기에 보안·개인정보 요구사항, 설계검토, 코드·취약점 시험, 승인된 배포와 변경추적을 포함한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) SDLC 성과관리 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(보안검토율·시험률·취약점 조치율, SAST·DAST·SCA 추적, 경영 검토와 개선 루프를 운영한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?
  4) SDLC 단계별 보안검토율·보안시험률·취약점 조치율을 측정하고 미달 항목을 개선하는가?', '보안 요구사항, 위협모델·설계검토, 코드리뷰, SAST/DAST/SCA 결과, 결함조치 티켓, 배포·이관 승인 기록. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표. 단계별 보안검토율·시험률·취약점 조치율 및 개선조치 기록.', ARRAY['2.8.1', '2.8.2', '2.8.3', '2.8.4', '2.8.5', '2.8.6']::text[], ARRAY['PR.PS-06']::text[], '단계별 보안 활동은 존재하지만 SDLC 전체를 관통하는 성과지표와 모니터링·개선 루프가 부족하다.', 'PR.PS-06 - 안전한 소프트웨어 개발 활동을 SDLC 전 과정에 통합하고 그 이행과 효과를 지속적으로 모니터링해야 한다.', 'e906e2368248088b65965d1c2b7e3fce0fa5efc37aa57a0452baf33f2293a2d9') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000068', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000094' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000069', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000094' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000070', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000094' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000071', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000094' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000072', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000094' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000073', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000094' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000186', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000094' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000095', '050000000001', 'SCF-C-01', 'common', '승인된 보안 구성의 수립·유지와 비인가 구성 변경 방지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000095', '0.1', 'Secure configuration', '하드웨어·소프트웨어·서비스의 승인된 보안 구성기준선이 수립·유지되고 비인가 변경이 통제된다.', '조직은 다음을 운영 목표로 정한다: 승인된 보안 구성의 수립·유지와 비인가 구성 변경 방지. 이를 위해 2.9.1 변경관리, 2.10.1 보안시스템 운영, 2.10.2 클라우드 보안에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 PR.PS-01 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 서버·단말·네트워크·클라우드·보안장비·응용프로그램의 구성과 변경에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', 'IT 운영/구성관리 책임자', '정보보호, 시스템 소유자, 개발·배포, 변경승인위원회, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 승인된 보안 기준선과 최소기능 원칙을 적용하고 예외·변경을 사전 평가·승인하며 편차를 지속적으로 점검한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보시스템 관련 자산의 모든 변경내역을 관리할 수 있도록 절차를 수립·이행하고, 변경 전 시스템의 성능 및 보안에 미치는 영향을 분석하여야 한다. / 보안시스템 유형별로 관리자 지정, 최신 정책 업데이트, 룰셋 변경, 이벤트 모니터링 등의 운영절차를 수립·이행하고 보안시스템별 정책적용 현황을 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보시스템 관련 자산(하드웨어, 운영체제, 상용 소프트웨어 패키지 등) 변경에 관한 절차를 수립·이행하고 있는가?
  2) 정보시스템 관련 자산 변경을 수행하기 전 성능 및 보안에 미치는 영향을 분석하고 있는가?
  3) 조직에서 운영하고 있는 보안시스템에 대한 운영절차를 수립·이행하고 있는가?
  4) 승인된 보안 구성의 수립·유지와 비인가 구성 변경 방지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '구성 기준선·하드닝 체크리스트, 표준 이미지, 변경요청·영향분석·승인, 구성점검 결과, 예외대장. ISMS-P 2.9.1, 2.10.1, 2.10.2 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.9.1', '2.10.1', '2.10.2']::text[], ARRAY['PR.PS-01']::text[], NULL, NULL, '11f7c0629a144cf1f34409c7306af81642677618d49c83e0289b3ad99e1351b4') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000074', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000095' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000020', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000095' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000021', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000095' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000181', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000095' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000096', '050000000001', 'SCF-C-02', 'common', '비인가 소프트웨어와 코드의 설치·실행 방지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000096', '0.1', 'Secure configuration', '승인되지 않은 소프트웨어와 코드의 설치·실행이 조직의 플랫폼에서 제한된다.', '조직은 다음을 운영 목표로 정한다: 비인가 소프트웨어와 코드의 설치·실행 방지. 이를 위해 2.10.6 업무용 단말기기 보안, 2.10.9 악성코드 통제에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 PR.PS-05 결과가 지속적으로 달성되도록 관리해야 한다. 업무상 필요한 예외는 승인권자·적용기간·보완조치·재검토일을 정해 관리한다.', 'NIST Organizational Profile의 적용 범위에 포함된 서버·단말·네트워크·클라우드·보안장비·응용프로그램의 구성과 변경에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', 'IT 운영/구성관리 책임자', '정보보호, 시스템 소유자, 개발·배포, 변경승인위원회, 공급자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 승인된 보안 기준선과 최소기능 원칙을 적용하고 예외·변경을 사전 평가·승인하며 편차를 지속적으로 점검한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: PC, 모바일 기기 등 단말기기를 업무 목적으로 네트워크에 연결할 경우 기기 인증 및 승인, 접근 범위, 기기 보안설정 등의 접근통제 대책을 수립하고 주기적으로 점검하여야 한다. / 바이러스·웜·트로이목마·랜섬웨어 등의 악성코드로부터 개인정보 및 중요정보, 정보시스템 및 업무용 단말기 등을 보호하기 위하여 악성코드 예방·탐지·대응 등의 보호대책을 수립· 이행하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) PC, 노트북, 가상PC, 태블릿 등 업무에 사용되는 단말기에 대하여 기기인증, 승인, 접근범위 설정, 기기 보안설정 등의 보안 통제 정책을 수립·이행하고 있는가?
  2) 업무용 단말기를 통하여 개인정보 및 중요정보가 유출되는 것을 방지하기 위하여 자료공유프로그램 사용 금지, 공유설정 제한, 무선망 이용 통제 등의 정책을 수립· 이행하고 있는가?
  3) 업무용 모바일 기기의 분실, 도난 등으로 인한 개인정보 및 중요정보의 유·노출을 방지하기 위하여 보안대책을 적용하고 있는가?
  4) 비인가 소프트웨어와 코드의 설치·실행 방지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '구성 기준선·하드닝 체크리스트, 표준 이미지, 변경요청·영향분석·승인, 구성점검 결과, 예외대장. ISMS-P 2.10.6, 2.10.9 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.10.6', '2.10.9']::text[], ARRAY['PR.PS-05']::text[], NULL, NULL, '5196f47595ad1a519576ecc67047c378a1212c8bae0b449ea11379f19678f300') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000025', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000096' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000028', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000096' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000185', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000096' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000097', '050000000001', 'SUP-C-01', 'common', '외부 서비스와 공급자 활동에서 발생하는 보안 이상 및 침해 징후 탐지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000097', '0.1', 'Supplier relationships security', '외부 서비스 제공자의 활동과 제공 서비스에서 발생하는 보안 이상 및 침해 징후가 탐지된다.', '조직은 다음을 운영 목표로 정한다: 외부 서비스와 공급자 활동에서 발생하는 보안 이상 및 침해 징후 탐지. 이를 위해 2.3.3 외부자 보안 이행 관리, 2.10.2 클라우드 보안, 2.4.5 보호구역 내 작업, 2.6.6 원격접근 통제에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 DE.CM-06 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직의 정보·시스템·서비스에 접근하거나 핵심 기능을 제공하는 공급자·수탁자·클라우드 및 공급망에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '구매·계약/공급자 위험관리 책임자', 'CISO, CPO, 법무, 업무부서, IT 운영, 재무, 감사, 공급자 담당자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 공급자를 중요도·의존도·접근범위로 분류하고 선정·계약·운영·변경·종료 전 과정의 보안 요구와 성과를 관리한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 계약서, 협정서, 내부정책에 명시된 정보보호 및 개인정보보호 요구사항에 따라 외부자의 보호대책 이행 여부를 주기적인 점검 또는 감사 등 관리·감독하여야 한다. / 클라우드 서비스 이용 시 서비스 유형(SaaS, PaaS, IaaS 등)에 따른 비인가 접근, 설정 오류 등에 따라 중요정보와 개인정보가 유·노출되지 않도록 관리자 접근 및 보안 설정 등에 대한 보호대책을 수립·이행하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 외부자가 계약서, 협정서, 내부정책에 명시된 정보보호 및 개인정보보호 요구사항을 준수하고 있는지 주기적으로 점검 또는 감사를 수행하고 있는가?
  2) 외부자에 대한 점검 또는 감사 시 발견된 문제점에 대하여 개선계획을 수립·이행하고 있는가?
  3) 개인정보 처리업무를 위탁받은 수탁자가 관련 업무를 제3자에게 재위탁하는 경우 위탁자의 동의를 받도록 하고 있는가?
  4) 외부 서비스와 공급자 활동에서 발생하는 보안 이상 및 침해 징후 탐지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
  5) 공급자 활동·외부 서비스의 로그와 경보를 통해 실제 이상징후를 탐지·조사·조치하는가?', '공급자 목록·등급, 실사·위험평가, 계약 보안조항·SLA, 모니터링·감사 결과, 사고통보·계약종료·접근회수 기록. ISMS-P 2.3.3, 2.10.2, 2.4.5, 2.6.6 관련 정책·설정·운영기록의 최신본과 표본. 공급자 활동 로그, 외부 서비스 경보, 조사 티켓과 조치·종결 기록.', ARRAY['2.3.3', '2.10.2', '2.4.5', '2.6.6']::text[], ARRAY['DE.CM-06']::text[], NULL, NULL, '9abc9130f272f125810b0e218daf14314233c0211220c92779ed93773262fcd7') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000044', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000097' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000021', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000097' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000050', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000097' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000064', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000097' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000111', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000097' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000098', '050000000001', 'SUP-C-02', 'common', '외부 의존성 파악·전달', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000098', '0.1', 'Supplier relationships security', '조직이 의존하는 외부 제품·역량·서비스가 식별되고 관련 이해관계자에게 전달된다.', '조직은 다음을 운영 목표로 정한다: 외부 의존성 파악·전달. 이를 위해 2.3.1 외부자 현황 관리, 2.10.2 클라우드 보안, 1.2.1 정보자산 식별에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 GV.OC-05 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직의 정보·시스템·서비스에 접근하거나 핵심 기능을 제공하는 공급자·수탁자·클라우드 및 공급망에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '구매·계약/공급자 위험관리 책임자', 'CISO, CPO, 법무, 업무부서, IT 운영, 재무, 감사, 공급자 담당자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 공급자를 중요도·의존도·접근범위로 분류하고 선정·계약·운영·변경·종료 전 과정의 보안 요구와 성과를 관리한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 업무의 일부(개인정보취급, 정보보호, 정보시스템 운영 또는 개발 등)를 외부에 위탁하거나 외부의 시설 또는 서비스(집적정보통신시설, 클라우드 서비스, 애플리케이션 서비스 등)를 이용하는 경우 그 현황을 식별하고 법적 요구사항 및 외부 조직·서비스로부터 발생되는 위험을 파악하여 적절한 보호대책을 마련하여야 한다. / 클라우드 서비스 이용 시 서비스 유형(SaaS, PaaS, IaaS 등)에 따른 비인가 접근, 설정 오류 등에 따라 중요정보와 개인정보가 유·노출되지 않도록 관리자 접근 및 보안 설정 등에 대한 보호대책을 수립·이행하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 관리체계 범위 내에서 발생하고 있는 업무 위탁 및 외부 시설·서비스의 이용 현황을 식별하고 있는가?
  2) 업무 위탁 및 외부 시설·서비스의 이용에 따른 법적 요구사항과 위험을 파악하고 적절한 보호대책을 마련하고 있는가?
  3) 클라우드 서비스 제공자와 정보보호 및 개인정보보호에 대한 책임과 역할을 명확히 정의하고 이를 계약서(SLA 등)에 반영하고 있는가?
  4) 외부 의존성 파악·전달의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
  5) 외부 의존성 식별 결과와 변경사항이 담당자에게 전달되고 수신·갱신 이력이 관리되는가?', '공급자 목록·등급, 실사·위험평가, 계약 보안조항·SLA, 모니터링·감사 결과, 사고통보·계약종료·접근회수 기록. ISMS-P 2.3.1, 2.10.2, 1.2.1 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.3.1', '2.10.2', '1.2.1']::text[], ARRAY['GV.OC-05']::text[], NULL, NULL, 'c9a6ec60c3501469c930e7a7228f5063ffecfb1afb0a2e16ced6f29244460a33') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000042', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000098' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000021', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000098' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000007', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000098' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000117', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000098' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000099', '050000000001', 'SUP-C-03', 'common', '공급망 위험관리 체계 수립·합의', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000099', '0.1', 'Supplier relationships security', '공급망 위험관리 정책·전략·목표가 승인되고 내부 부서·공급자 등 주요 관계자와 합의된다.', '조직은 다음을 운영 목표로 정한다: 공급망 위험관리 체계 수립·합의. 이를 위해 2.3.1 외부자 현황 관리, 1.1.5 정책 수립, 3.3.2 개인정보 처리 업무 위탁에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 GV.SC-01 결과가 지속적으로 달성되도록 관리해야 한다.
 최고경영자(CEO)와 경영진은 공급망 위험관리 정책·전략·목표를 승인한다. 기존 통제 소유자는 실무 수행·보고 및 승인사항의 이행 책임을 유지한다.', 'NIST Organizational Profile의 적용 범위에 포함되고 개인정보를 처리하는 조직의 정보·시스템·서비스에 접근하거나 핵심 기능을 제공하는 공급자·수탁자·클라우드 및 공급망에 적용한다. 비적용 시 처리현황·법적 근거·위험평가와 승인자를 기록한다.', '구매·계약/공급자 위험관리 책임자', '최고경영자(CEO) / 경영진, CISO, CPO, 법무, 업무부서, IT 운영, 재무, 감사, 공급자 담당자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 공급자를 중요도·의존도·접근범위로 분류하고 선정·계약·운영·변경·종료 전 과정의 보안 요구와 성과를 관리한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 업무의 일부(개인정보취급, 정보보호, 정보시스템 운영 또는 개발 등)를 외부에 위탁하거나 외부의 시설 또는 서비스(집적정보통신시설, 클라우드 서비스, 애플리케이션 서비스 등)를 이용하는 경우 그 현황을 식별하고 법적 요구사항 및 외부 조직·서비스로부터 발생되는 위험을 파악하여 적절한 보호대책을 마련하여야 한다. / 정보보호와 개인정보보호 정책 및 시행문서를 수립·작성하며, 이때 조직의 정보보호와 개인정보보호 방침 및 방향을 명확하게 제시하여야 한다. 또한 정책과 시행문서는 경영진의 승인을 받고, 임직원 및 관련자에게 이해하기 쉬운 형태로 전달하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.
 최고경영자(CEO)·경영진의 검토·승인 범위와 위임전결 기준을 정하고 해당 결과를 기록한다.', '1) 관리체계 범위 내에서 발생하고 있는 업무 위탁 및 외부 시설·서비스의 이용 현황을 식별하고 있는가?
  2) 업무 위탁 및 외부 시설·서비스의 이용에 따른 법적 요구사항과 위험을 파악하고 적절한 보호대책을 마련하고 있는가?
  3) 조직이 수행하는 모든 정보보호 및 개인정보보호 활동의 근거를 포함하는 최상위 수준의 정보보호 및 개인정보보호 정책을 수립하고 있는가?
  4) 공급망 위험관리 체계 수립·합의의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
  5) 공급망 위험관리 정책·전략·목표의 승인 주체와 검토 주기가 정의되어 있는가?
  6) 내부 부서·공급자 등 주요 관계자와의 합의 및 변경 이력이 관리되는가?
 추가 확인) 최고경영자(CEO)·경영진의 검토·승인 역할과 통제 소유자의 실무 책임이 구분되고 관련 기록이 관리되는가?', '공급자 목록·등급, 실사·위험평가, 계약 보안조항·SLA, 모니터링·감사 결과, 사고통보·계약종료·접근회수 기록. ISMS-P 2.3.1, 1.1.5, 3.3.2 관련 정책·설정·운영기록의 최신본과 표본.
 최고경영자(CEO)·경영진 검토·승인 기록 및 위임전결 기준.', ARRAY['2.3.1', '1.1.5', '3.3.2']::text[], ARRAY['GV.SC-01']::text[], NULL, NULL, 'c06f97f2cd89a16d0b563904785ccabb28a5215b142a21566b24149993833845') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000042', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000099' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000005', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000099' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000094', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000099' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000134', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000099' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000100', '050000000001', 'SUP-C-04', 'common', '공급망 참여자 역할·책임 수립·조정', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000100', '0.1', 'Supplier relationships security', '공급자·고객·내부 담당자 간 사이버보안 역할과 책임이 수립·조정·전달된다.', '조직은 다음을 운영 목표로 정한다: 공급망 참여자 역할·책임 수립·조정. 이를 위해 2.3.2 외부자 계약 시 보안, 3.3.2 개인정보 처리 업무 위탁에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 GV.SC-02 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함되고 개인정보를 처리하는 조직의 정보·시스템·서비스에 접근하거나 핵심 기능을 제공하는 공급자·수탁자·클라우드 및 공급망에 적용한다. 비적용 시 처리현황·법적 근거·위험평가와 승인자를 기록한다.', '구매·계약/공급자 위험관리 책임자', 'CISO, CPO, 법무, 업무부서, IT 운영, 재무, 감사, 공급자 담당자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 공급자를 중요도·의존도·접근범위로 분류하고 선정·계약·운영·변경·종료 전 과정의 보안 요구와 성과를 관리한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 외부 서비스를 이용하거나 외부자에게 업무를 위탁하는 경우 이에 따른 정보보호 및 개인정보보호 요구사항을 식별하고, 관련 내용을 계약서 또는 협정서 등에 명시하여야 한다. / 개인정보 처리업무를 제3자에게 위탁하는 경우 위탁하는 업무의 내용과 수탁자 등 관련사항을 공개하여야 한다. 또한 재화 또는 서비스를 홍보하거나 판매를 권유하는 업무를 위탁하는 경우 위탁하는 업무의 내용과 수탁자를 정보주체에게 알려야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 중요정보 및 개인정보 처리와 관련된 외부 서비스 및 위탁 업체를 선정하는 경우 정보보호 및 개인정보 보호 역량을 고려하도록 절차를 마련하고 있는가?
  2) 외부 서비스 이용 및 업무 위탁에 따른 정보보호 및 개인정보보호 요구사항을 식별하고 이를 계약서 또는 협정서에 명시하고 있는가?
  3) 정보시스템 및 개인정보처리시스템 개발을 위탁하는 경우 개발 시 준수하여야 할 정보보호 및 개인정보보호 요구사항을 계약서에 명시하고 있는가?
  4) 공급망 참여자 역할·책임 수립·조정의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '공급자 목록·등급, 실사·위험평가, 계약 보안조항·SLA, 모니터링·감사 결과, 사고통보·계약종료·접근회수 기록. ISMS-P 2.3.2, 3.3.2 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.3.2', '3.3.2']::text[], ARRAY['GV.SC-02']::text[], NULL, NULL, '59adfa18b50b1c06addcbd7d4e8f9bed90512591fa53917257f9dac0204a2a61') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000043', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000100' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000094', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000100' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000135', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000100' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000101', '050000000001', 'SUP-C-05', 'common', '공급망 위험 대응 요구사항의 계약 통합', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000101', '0.1', 'Supplier relationships security', '공급망 위험 대응 요구사항이 공급자·제3자 계약과 협약에 반영되고 이행 여부가 관리된다.', '조직은 다음을 운영 목표로 정한다: 공급망 위험 대응 요구사항의 계약 통합. 이를 위해 2.3.2 외부자 계약 시 보안에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 GV.SC-05 결과가 지속적으로 달성되도록 관리해야 한다. 계약에는 사고 통지, 감사권, 재위탁 승인·제한, 계약 종료 시 계정 회수와 정보 반환·파기 요구사항을 포함한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직의 정보·시스템·서비스에 접근하거나 핵심 기능을 제공하는 공급자·수탁자·클라우드 및 공급망에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '구매·계약/공급자 위험관리 책임자', 'CISO, CPO, 법무, 업무부서, IT 운영, 재무, 감사, 공급자 담당자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 공급자를 중요도·의존도·접근범위로 분류하고 선정·계약·운영·변경·종료 전 과정의 보안 요구와 성과를 관리한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 외부 서비스를 이용하거나 외부자에게 업무를 위탁하는 경우 이에 따른 정보보호 및 개인정보보호 요구사항을 식별하고, 관련 내용을 계약서 또는 협정서 등에 명시하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 중요정보 및 개인정보 처리와 관련된 외부 서비스 및 위탁 업체를 선정하는 경우 정보보호 및 개인정보 보호 역량을 고려하도록 절차를 마련하고 있는가?
  2) 외부 서비스 이용 및 업무 위탁에 따른 정보보호 및 개인정보보호 요구사항을 식별하고 이를 계약서 또는 협정서에 명시하고 있는가?
  3) 정보시스템 및 개인정보처리시스템 개발을 위탁하는 경우 개발 시 준수하여야 할 정보보호 및 개인정보보호 요구사항을 계약서에 명시하고 있는가?
  4) 공급망 위험 대응 요구사항의 계약 통합의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
  5) 계약에 사고 통지·감사권·재위탁 제한·종료 시 정보 반환·파기 요구사항이 포함되는가?', '공급자 목록·등급, 실사·위험평가, 계약 보안조항·SLA, 모니터링·감사 결과, 사고통보·계약종료·접근회수 기록. ISMS-P 2.3.2 관련 정책·설정·운영기록의 최신본과 표본. 사고 통지·감사권·재위탁·계약 종료 조항과 이행 점검 기록.', ARRAY['2.3.2']::text[], ARRAY['GV.SC-05']::text[], NULL, NULL, 'b419d745657b98fc26afc355695c0392067f84f5b53f942419c6f31fef900bf1') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000043', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000101' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000138', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000101' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000102', '050000000001', 'SUP-C-06', 'common', '공급자·제3자 계약 전 위험·보안역량 평가', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000102', '0.1', 'Supplier relationships security', '관련 ISMS-P 요구사항을 기반으로 다음 CSF 결과를 달성한다: 공급자·파트너 선정 및 계약 전에 위험과 보안역량이 평가됨.', '조직은 공급자·제3자와 계약하기 전에 서비스 중요도, 정보·시스템 접근범위, 법적 요구사항, 보안역량 및 사고 영향을 평가해야 한다. 이를 위해 2.3.1 외부자 현황 관리와 2.3.2 외부자 계약 시 보안 요구사항을 선정·계약 절차에 반영하고 평가·승인·예외 기록을 관리한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직의 정보·시스템·서비스에 접근하거나 핵심 기능을 제공하는 공급자·수탁자·클라우드 및 공급망에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '구매·계약/공급자 위험관리 책임자', 'CISO, CPO, 법무, 업무부서, IT 운영, 재무, 감사, 공급자 담당자', '1) 공급자·외부 서비스 이용 현황과 계약 범위를 식별한다. 2) 서비스 중요도·의존도·데이터 접근·시스템 권한·법적 의무·사고 영향을 기준으로 계약 전 위험과 보안역량을 평가한다. 3) 평가 결과에 따라 보호대책과 계약상 보안 요구사항을 정하고 책임자의 승인을 받는다. 4) 계약 이후 변경·재평가·예외 및 개선사항을 기록·추적한다.', '1) 공급자·외부 서비스 선정 시 정보보호·개인정보보호 역량과 관련 위험을 평가하는 절차가 있는가?
  2) 계약 전에 중요도·의존도·데이터 접근·사고 영향을 평가하고 승인하는가?
  3) 평가 결과에서 도출된 보안 요구사항을 계약서 또는 협정서에 반영하는가?
  4) 평가 근거·승인·예외·보완조치와 재평가 결과를 기록하는가?', '공급자 목록·등급, 계약 전 위험·보안역량 평가표, 평가 승인·예외 기록, 계약 보안조항·SLA, 보완조치와 재평가 결과. ISMS-P 2.3.1, 2.3.2 관련 최신 기록과 표본.', ARRAY['2.3.1', '2.3.2']::text[], ARRAY['GV.SC-06']::text[], NULL, NULL, 'b83ae427c0a134241cc0f8ca09fed7d5a2a1c69d8bb68c9a2915bf30793ed3f6') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000042', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000102' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000043', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000102' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000139', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000102' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000103', '050000000001', 'SUP-C-07', 'common', '공급자·제3자를 사고 계획·대응·복구에 포함', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000103', '0.1', 'Supplier relationships security', '공급자·제3자가 사고대응 계획과 연락·공동훈련·복구·사후개선 활동에 포함된다.', '공급자와 제3자의 식별 기준, 사고대응·복구 역할과 권한, 사고 통보·상태 공유, 연락체계와 복구지원을 정한다. 공동훈련을 수행하고 결과를 사후 개선에 반영한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직의 정보·시스템·서비스에 접근하거나 핵심 기능을 제공하는 공급자·수탁자·클라우드 및 공급망에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '구매·계약/공급자 위험관리 책임자', 'CISO, CPO, 법무, 업무부서, IT 운영, 재무, 감사, 공급자 담당자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 공급자를 중요도·의존도·접근범위로 분류하고 선정·계약·운영·변경·종료 전 과정의 보안 요구와 성과를 관리한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 침해사고 및 개인정보 유출 등을 예방하고 사고 발생 시 신속하고 효과적으로 대응할 수 있도록 내·외부 침해시도의 탐지·대응·분석 및 공유를 위한 체계와 절차를 수립하고, 관련 외부기관 및 전문가들과 협조체계를 구축하여야 한다. / 외부 서비스를 이용하거나 외부자에게 업무를 위탁하는 경우 이에 따른 정보보호 및 개인정보보호 요구사항을 식별하고, 관련 내용을 계약서 또는 협정서 등에 명시하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 침해사고 및 개인정보 유출사고를 예방하고 사고 발생 시 신속하고 효과적으로 대응하기 위한 체계와 절차를 마련하고 있는가?
  2) 보안관제서비스 등 외부 기관을 통하여 침해사고 대응체계를 구축·운영하는 경우 침해사고 대응절차의 세부사항을 계약서에 반영하고 있는가?
  3) 침해사고의 모니터링, 대응 및 처리를 위하여 외부전문가, 전문업체, 전문기관 등과의 협조체계를 수립하고 있는가?
  4) 공급자·제3자를 사고 계획·대응·복구에 포함의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
  5) 공급자·제3자의 연락망·공동훈련·복구 참여와 사후개선 이력을 확인하는가?', '공급자 목록·등급, 실사·위험평가, 계약 보안조항·SLA, 모니터링·감사 결과, 사고통보·계약종료·접근회수 기록. ISMS-P 2.11.1, 2.3.2, 2.3.3 관련 정책·설정·운영기록의 최신본과 표본. 공급자 연락망, 공동훈련 계획·결과, 복구지원 및 사후개선 기록.', ARRAY['2.11.1', '2.3.2', '2.3.3']::text[], ARRAY['GV.SC-08']::text[], NULL, NULL, 'bcbe4c28c2f0b80c6b15acdd2c69d73a92237ab011420002ee495a58b8cc44be') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000029', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000103' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000043', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000103' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000044', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000103' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000141', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000103' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000104', '050000000001', 'SUP-C-08', 'common', '공급자 관계 종료 후 보안조치 계획 및 이행', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000104', '0.1', 'Supplier relationships security', '공급자 관계 종료 시 접근권한·키·자산·데이터·서비스 전환과 잔여 위험이 계획에 따라 처리된다.', '종료·해지·공급자 장애·지원 종료 상황별 보안조치를 계획한다. 계정·접근권한·키를 회수하고 자산·데이터의 반환·파기, 서비스 전환과 EOL 대응을 수행한다. 잔여 위험의 소유자·처리기한·종결기준을 정하고 결과를 검증한다.', 'NIST Organizational Profile의 적용 범위에 포함되고 개인정보를 처리하는 조직의 정보·시스템·서비스에 접근하거나 핵심 기능을 제공하는 공급자·수탁자·클라우드 및 공급망에 적용한다. 비적용 시 처리현황·법적 근거·위험평가와 승인자를 기록한다.', '구매·계약/공급자 위험관리 책임자', 'CISO, CPO, 법무, 업무부서, IT 운영, 재무, 감사, 공급자 담당자', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 공급자를 중요도·의존도·접근범위로 분류하고 선정·계약·운영·변경·종료 전 과정의 보안 요구와 성과를 관리한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 외부자 계약만료, 업무종료, 담당자 변경 시에는 제공한 정보자산 반납, 정보시스템 접근계정 삭제, 중요정보 파기, 업무 수행 중 취득정보의 비밀유지 확약서 징구 등의 보호대책을 이행하여야 한다. / 개인정보의 보유기간 및 파기 관련 내부 정책을 수립하고 개인정보의 보유기간 경과, 처리목적 달성 등 파기 시점이 도달한 때에는 파기의 안전성 및 완전성이 보장될 수 있는 방법으로 지체 없이 파기하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 외부자 계약만료, 업무 종료, 담당자 변경 시 공식적인 절차에 따른 정보자산 반납, 정보시스템 접근계정 삭제, 비밀유지 확약서 징구 등이 이루어질 수 있도록 보안대책을 수립·이행하고 있는가?
  2) 외부자 계약 만료 시 위탁 업무와 관련하여 외부자가 중요정보 및 개인정보를 보유하고 있는지 확인하고 이를 회수·파기할 수 있도록 절차를 수립·이행하고 있는가?
  3) 개인정보의 보유기간 및 파기와 관련된 내부 정책을 수립하고 있는가?
  4) 계약 종료 후 잔여 위험 처리 활동을 계획의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
  5) 관계 종료 후 잔여 위험의 소유자·처리기한·종결기준과 완료 검증이 기록되는가?', '공급자 목록·등급, 실사·위험평가, 계약 보안조항·SLA, 모니터링·감사 결과, 사고통보·계약종료·접근회수 기록. ISMS-P 2.3.4, 3.4.1 관련 정책·설정·운영기록의 최신본과 표본. 계정·키 회수, 자산·데이터 반환·파기, 서비스 전환, EOL 및 잔여 위험 종결 기록.', ARRAY['2.3.4', '3.4.1']::text[], ARRAY['GV.SC-10']::text[], NULL, NULL, 'b380d6f63e21e410add746399fad26db4c1e9f4ea806d783a91585f02d777a80') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000045', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000104' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000097', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000104' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000143', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000104' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000105', '050000000001', 'SUP-E-01', 'enhancement', '공급망 위험평가·개선 프로세스의 ERM 통합', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000105', '0.1', 'Supplier relationships security', '공급망 위험평가와 개선 결과가 사이버보안 위험관리 및 전사 위험관리 체계에 통합된다.', '공급망 위험평가 결과와 개선과제를 전사 위험등록부에 반영하고 책임자·기한·우선순위를 지정한다. 경영진 보고와 정기 추적을 통해 잔여 위험과 개선성과를 전사 위험관리 의사결정에 반영한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직의 정보·시스템·서비스에 접근하거나 핵심 기능을 제공하는 공급자·수탁자·클라우드 및 공급망에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '구매·계약/공급자 위험관리 책임자', 'CISO, CPO, 법무, 업무부서, IT 운영, 재무, 감사, 공급자 담당자', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 공급망 위험을 사이버보안·ERM 위험등록부와 평가·수용·보고·개선 절차에 통합하고, 중대 위험의 경영진 상향보고와 조치 추적 기준을 마련한다. 3) 공급자를 중요도·의존도·접근범위로 분류하고 선정·계약·운영·변경·종료 전 과정의 보안 요구와 성과를 관리한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다. 공급망 위험평가 결과와 개선과제를 ERM 위험등록부·보고체계·개선추적 절차에 연결한다.', '1) 공급망 위험평가·개선 프로세스의 ERM 통합 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(공급망 위험을 사이버보안·ERM 위험등록부와 평가·수용·보고·개선 절차에 통합하고, 중대 위험의 경영진 상향보고와 조치 추적 기준을 마련한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?
  4) 공급망 위험평가 결과와 개선과제가 ERM 위험등록부에 반영되고 책임자·기한·잔여위험이 추적되는가?', '공급자 목록·등급, 실사·위험평가, 계약 보안조항·SLA, 모니터링·감사 결과, 사고통보·계약종료·접근회수 기록. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['2.3.1', '1.2.3']::text[], ARRAY['GV.SC-03']::text[], '2.3.1은 외부 서비스 위험 식별·보호대책을, 1.2.3은 정보보호 위험평가를 요구하지만 공급망 위험을 사이버보안·ERM의 위험평가·개선 프로세스에 통합하도록 명시하지 않는다.', 'GV.SC-03 - 공급망 위험관리가 사이버보안·전사 위험관리에 통합됨', 'edda71821e12a876b1ded2db3ec3a5198981a3b91eb8503ab995cd4b88b39dee') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000042', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000105' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000009', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000105' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000136', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000105' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000106', '050000000001', 'SUP-E-02', 'enhancement', '공급자 위험도 우선순위화', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000106', '0.1', 'Supplier relationships security', '공급자의 중요도·의존도·데이터 접근·대체 가능성에 따라 위험도가 등급화되고 차등 통제가 적용된다.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: 공급자 위험도 우선순위화. 중요도·의존도·위험수준에 따라 공급자를 등급화하고 우선순위화하는 기준을 명확히 만들고, 차등 통제를 적용한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직의 정보·시스템·서비스에 접근하거나 핵심 기능을 제공하는 공급자·수탁자·클라우드 및 공급망에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '구매·계약/공급자 위험관리 책임자', 'CISO, CPO, 법무, 업무부서, IT 운영, 재무, 감사, 공급자 담당자', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 중요도·의존도·위험수준에 따라 공급자를 등급화하고 우선순위화하는 기준을 명확히 만들고, 차등 통제를 적용한다. 3) 공급자를 중요도·의존도·접근범위로 분류하고 선정·계약·운영·변경·종료 전 과정의 보안 요구와 성과를 관리한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 공급자 위험도 우선순위화 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(중요도·의존도·위험수준에 따라 공급자를 등급화하고 우선순위화하는 기준을 명확히 만들고, 차등 통제를 적용한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?', '공급자 목록·등급, 실사·위험평가, 계약 보안조항·SLA, 모니터링·감사 결과, 사고통보·계약종료·접근회수 기록. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['2.3.1', '2.3.2']::text[], ARRAY['GV.SC-04']::text[], '공급자 현황·위험 파악과 선정 시 보안역량 고려는 있으나 중요도·의존도·위험수준에 따라 공급자를 등급화하고 우선순위화하는 기준이 명확하지 않다.', 'GV.SC-04 - 공급자가 중요도 기준으로 파악·우선순위화됨', 'bce46e726c3c43d02c12066c4bdfa2b556f4b055fa4309a25983607d91d2832e') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000042', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000106' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000043', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000106' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000137', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000106' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000107', '050000000001', 'SUP-E-03', 'enhancement', '공급자 관계 전 기간 위험관리', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000107', '0.1', 'Supplier relationships security', '공급자와 제3자가 제공하는 제품·서비스의 위험이 선정·계약·운영·변경·종료 전 기간에 걸쳐 관리된다.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: 공급자 관계 전 기간 위험관리. 공급자 위험 등록부와 등급 기준을 운영하고 선정·계약·운영·변경·종료 단계별 평가·대응·모니터링을 연결한다. 공급자가 제공하는 제품·서비스뿐 아니라 다른 제3자가 발생시키는 위험도 식별·평가·추적한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직의 정보·시스템·서비스에 접근하거나 핵심 기능을 제공하는 공급자·수탁자·클라우드 및 공급망에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '구매·계약/공급자 위험관리 책임자', 'CISO, CPO, 법무, 업무부서, IT 운영, 재무, 감사, 공급자 담당자', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 공급자 위험 등록부와 등급 기준을 운영하고 선정·계약·운영·변경·종료 단계별 평가·대응·모니터링을 연결한다. 3) 공급자를 중요도·의존도·접근범위로 분류하고 선정·계약·운영·변경·종료 전 과정의 보안 요구와 성과를 관리한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 공급자 관계 전 기간 위험관리 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(공급자 위험 등록부와 등급 기준을 운영하고 선정·계약·운영·변경·종료 단계별 평가·대응·모니터링을 연결한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?', '공급자 목록·등급, 실사·위험평가, 계약 보안조항·SLA, 모니터링·감사 결과, 사고통보·계약종료·접근회수 기록. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['2.3.3']::text[], ARRAY['GV.SC-07']::text[], '공급자 관계 전 기간의 위험 기록·우선순위화·평가·대응·지속 모니터링을 포괄하는 요구가 부족하다.', 'GV.SC-07 - 공급자 관련 위험을 이해·기록·우선순위화·평가·대응·모니터링함', '9186fe4eef8a5913a09600ad7fc10371207de81da8a9796e70e98bb26ab87775') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000044', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000107' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000140', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000107' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000108', '050000000001', 'SUP-E-04', 'enhancement', '공급 제품·서비스 수명주기 보안·성과관리', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000108', '0.1', 'Supplier relationships security', '공급 제품·서비스의 기획·조달·개발·운영·폐기 단계별 보안활동과 성과가 관리된다.', '공급 제품·서비스의 기획·조달·개발·운영·폐기 단계별 보안활동과 책임을 정한다. 공급망 KPI와 검토 주기를 운영하고 미흡사항을 개선계획에 등록·추적한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직의 정보·시스템·서비스에 접근하거나 핵심 기능을 제공하는 공급자·수탁자·클라우드 및 공급망에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '구매·계약/공급자 위험관리 책임자', 'CISO, CPO, 법무, 업무부서, IT 운영, 재무, 감사, 공급자 담당자', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 공급망 보안을 사이버보안·ERM 거버넌스에 통합하고 수명주기 KPI, 책임자, 검토·개선 주기를 운영한다. 3) 공급자를 중요도·의존도·접근범위로 분류하고 선정·계약·운영·변경·종료 전 과정의 보안 요구와 성과를 관리한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 공급망 보안 ERM 통합·성과관리 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(공급망 보안을 사이버보안·ERM 거버넌스에 통합하고 수명주기 KPI, 책임자, 검토·개선 주기를 운영한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?
  4) 공급망 KPI·책임자·검토 주기가 정의되고 단계별 성과와 개선조치가 추적되는가?', '공급자 목록·등급, 실사·위험평가, 계약 보안조항·SLA, 모니터링·감사 결과, 사고통보·계약종료·접근회수 기록. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표. 수명주기 단계별 보안활동 기록, 공급망 KPI, 검토회의 및 개선조치 추적표.', ARRAY['2.3.3', '2.3.4', '2.3.1']::text[], ARRAY['GV.SC-09']::text[], '공급망 보안 관행의 ERM 통합과 기술 제품·서비스 전 수명주기 성과 모니터링 요구가 부족하다.', 'GV.SC-09 - 공급망 보안 관행을 사이버보안 및 ERM 프로그램에 통합하고, 기술 제품·서비스 수명주기 전반에서 성과를 모니터링함', '4ea9d49e2ccb00da8adfa24044b8bcd1c8acee80419ea0c25eb5741fe3888a93') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000044', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000108' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000045', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000108' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000042', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000108' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000142', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000108' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000109', '050000000001', 'SUP-E-05', 'enhancement', '핵심 공급자 식별 및 도입 전 위험평가', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000109', '0.1', 'Supplier relationships security', 'ISMS-P의 잔여 미충족 범위를 보완하여 다음 CSF 결과를 달성한다: 핵심 공급자가 식별되고 조달·도입 전에 사이버보안 위험이 평가됨.', '조직은 서비스 중요도, 대체 가능성, 데이터·시스템 접근, 의존성·집중도 및 사고 영향을 기준으로 핵심 공급자를 식별해야 한다. 식별된 공급자는 계약·조달·도입 전에 사이버보안 위험을 평가하고 평가 결과, 승인, 보완조치 및 재평가 기준을 기록한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직의 정보·시스템·서비스에 접근하거나 핵심 기능을 제공하는 공급자·수탁자·클라우드 및 공급망에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '구매·계약/공급자 위험관리 책임자', 'CISO, CPO, 법무, 업무부서, IT 운영, 재무, 감사, 공급자 담당자', '1) 핵심 공급자 식별 기준과 평가 대상을 정의한다. 2) 중요도·대체 가능성·데이터 접근·시스템 의존성·집중도·사고 영향을 기준으로 후보를 식별한다. 3) 계약·조달·도입 전에 위험과 보안역량을 평가하고 승인·보완조치·예외를 기록한다. 4) 서비스·위험 변화와 사고 발생 시 핵심 공급자 지정 및 평가 결과를 재검토한다.', '1) 핵심 공급자 식별 기준과 평가 책임자가 승인된 문서에 정의되어 있는가?
  2) 중요도·대체 가능성·데이터 접근·시스템 의존성·집중도·사고 영향을 기준으로 핵심 공급자를 식별하는가?
  3) 식별된 핵심 공급자를 계약·조달·도입 전에 위험평가하고 결과를 승인하는가?
  4) 평가 결과에 따른 보완조치·예외·재평가가 추적되는가?', '핵심 공급자 선정 기준, 공급자 목록·등급, 도입 전 위험·보안역량 평가표, 승인·예외 기록, 보완조치 및 재평가 결과.', ARRAY['2.3.1', '2.3.2']::text[], ARRAY['ID.RA-10']::text[], 'ISMS-P 2.3.1과 2.3.2는 외부자 현황 및 계약상 보안 요구사항을 다루지만, 핵심 공급자 식별 기준과 조달·도입 전 사이버보안 위험평가 절차를 명시적으로 요구하지 않는다.', 'ID.RA-10 - 핵심 공급자가 식별되고 조달·도입 전에 사이버보안 위험이 평가됨', '1efcaa546f28d0320c0906d03c617f14c4d74e71fee1481e1fca1d662f2869b8') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000042', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000109' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000043', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000109' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000164', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000109' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000110', '050000000001', 'SUP-L-01', 'local', '영업의 양도 등에 따른 개인정보 이전', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000110', '0.1', 'Supplier relationships security', '영업 양도·합병 등에 따른 개인정보 이전이 적법하게 통지되고 제한된 목적 안에서 이루어진다.', '영업의 양도·합병 등으로 개인정보를 이전하거나 이전받는 경우 정보주체 통지 등 적절한 보호조치를 수립·이행하여야 한다. 정보주체에게 이전 사실·목적·항목·받는 자를 통지하고 거부 또는 권리행사 방법을 제공한다.', '영업 전부·일부의 양도, 합병, 분할 등으로 개인정보가 다른 자에게 이전되는 경우에 적용한다. 해당하지 않는 경우 개인정보 처리현황과 법적 검토를 근거로 비적용 사유 및 승인자를 기록한다.', '개인정보보호책임자(CPO) / 개인정보보호 담당부서', '경영기획, 법무, M&A 담당, 고객지원, 정보보호', '1) 개인정보 처리현황과 법적 근거를 식별한다. 2) 다음 인증기준을 정책·업무절차·시스템에 반영한다: 영업의 양도·합병 등으로 개인정보를 이전하거나 이전받는 경우 정보주체 통지 등 적절한 보호조치를 수립·이행하여야 한다. 3) 설계·운영 시 다음 확인사항을 검토한다: 영업의 전부 또는 일부의 양도·합병 등으로 개인정보를 다른 사람에게 이전하는 경우 필요한 사항을 사전에 정보주체에게 알리고 있는가? / 개인정보를 이전받는 자는 법적 통지 요건에 해당될 경우 개인정보를 이전받은 사실 등 필요한 사항을 정보주체에게 지체 없이 알리고 있는가? 4) 동의·통지·처리·제공·파기 등 이행 기록을 보관하고 법령·서비스 변경 시 재검토한다.', '1) 영업의 전부 또는 일부의 양도·합병 등으로 개인정보를 다른 사람에게 이전하는 경우 필요한 사항을 사전에 정보주체에게 알리고 있는가?
  2) 개인정보를 이전받는 자는 법적 통지 요건에 해당될 경우 개인정보를 이전받은 사실 등 필요한 사항을 정보주체에게 지체 없이 알리고 있는가?
  3) 개인정보를 이전받는 자는 이전 당시의 본래 목적으로만 개인정보를 이용하거나 제3자에게 제공하고 있는가?', '이전 대상·목적 검토, 사전·사후 통지문과 발송 기록, 이전 계약, 데이터 인계·접근통제 기록', ARRAY['3.3.3']::text[], ARRAY[]::text[], NULL, NULL, '164df359cd2cfc9b050f6e71feeeca9cdee14c4b893a6322129ffead06b53c59') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000095', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000110' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000111', '050000000001', 'SNS-C-01', 'common', '네트워크·환경의 비인가 논리적 접근과 사용 방지', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000111', '0.1', 'System and network security', '네트워크·클라우드·가상환경·원격접근에서 비인가 논리적 접근과 사용이 방지된다.', '조직은 다음을 운영 목표로 정한다: 네트워크·환경의 비인가 논리적 접근과 사용 방지. 이를 위해 2.6.1 네트워크 접근, 2.6.2 정보시스템 접근, 2.6.5 무선 네트워크 접근, 2.6.6 원격접근 통제, 2.6.7 인터넷 접속 통제, 2.10.1 보안시스템 운영, 2.10.2 클라우드 보안, 2.10.3 공개서버 보안에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 PR.IR-01 결과가 지속적으로 달성되도록 관리해야 한다. 적용 환경에는 온프레미스 네트워크, 클라우드, 가상화 환경과 원격접근 경로를 포함한다.', 'NIST Organizational Profile의 적용 범위에 포함된 온프레미스·클라우드·원격·무선 환경의 네트워크, 서버, 엔드포인트 및 통신 경로에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '인프라/네트워크 보안 책임자', '정보보호, IT 운영, 클라우드·시스템 소유자, 개발, 공급자, 업무부서', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 네트워크 경계·구간·프로토콜·접속경로를 식별하고 분리, 접근통제, 암호화, 가용성 및 보안장비 정책을 적용한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 네트워크에 대한 비인가 접근을 통제하기 위하여 IP관리, 단말인증 등 관리절차를 수립· 이행하고, 업무목적 및 중요도에 따라 네트워크 분리(DMZ, 서버팜, DB존, 개발존 등)와 접근통제를 적용하여야 한다. / 서버, 네트워크시스템 등 정보시스템에 접근을 허용하는 사용자, 접근제한 방식, 안전한 접근수단 등을 정의하여 통제하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 조직의 네트워크에 접근할 수 있는 모든 경로를 식별하고 접근통제 정책에 따라 내부 네트워크는 인가된 사용자만이 접근할 수 있도록 통제하고 있는가?
  2) 서비스, 사용자 그룹, 정보자산의 중요도, 법적 요구사항에 따라 네트워크 영역을 물리적 또는 논리적으로 분리하고 각 영역 간 접근통제를 적용하고 있는가?
  3) 네트워크 대역별 IP주소 부여 기준을 마련하고 데이터베이스 서버 등 외부 연결이 필요하지 않은 경우 사설 IP로 할당하는 등의 대책을 적용하고 있는가?
  4) 네트워크·환경의 비인가 논리적 접근과 사용 방지의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '네트워크 구성도, 방화벽·보안그룹 규칙, 원격·무선접속 설정, 암호화 구성, IDS/IPS/WAF 로그, 규칙 검토 기록. ISMS-P 2.6.1, 2.6.2, 2.6.5, 2.6.6, 2.6.7, 2.10.1, 2.10.2, 2.10.3 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['2.6.1', '2.6.2', '2.6.5', '2.6.6', '2.6.7', '2.10.1', '2.10.2', '2.10.3']::text[], ARRAY['PR.IR-01']::text[], NULL, NULL, 'd744e3a0b0906a3a3337c072766576552e9a42731132196bb548e47b55487057') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000059', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000111' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000060', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000111' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000063', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000111' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000064', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000111' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000065', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000111' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000020', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000111' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000021', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000111' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000022', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000111' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000177', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000111' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000112', '050000000001', 'TVM-C-01', 'common', '자산 취약점 식별·검증·기록', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000112', '0.1', 'Threat and vulnerability management', '자산의 취약점이 식별·검증·기록되고 위험도별 기한 내 조치와 완료 검증이 이루어진다.', '조직은 다음을 운영 목표로 정한다: 자산 취약점 식별·검증·기록. 이를 위해 2.8.2 보안 요구사항 검토 및 시험, 2.11.2 취약점 점검 및 조치에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 ID.RA-01 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 자산·서비스·공급망에 영향을 주는 위협정보, 취약점, 패치 및 보안 제보에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '취약점/위협정보 관리 책임자', 'SOC, IT 운영, 개발, 자산소유자, 공급자 관리, 위험관리, 사고대응', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 신뢰할 수 있는 위협·취약점 정보를 수집·검증하고 자산 중요도와 연계해 우선순위·조치기한·예외·재검증을 관리한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 사전 정의된 보안 요구사항에 따라 정보시스템이 도입 또는 구현되었는지를 검토하기 위하여 법적 요구사항 준수, 최신 보안취약점 점검, 안전한 코딩 구현, 개인정보 영향평가 등의 검토 기준과 절차를 수립·이행하고, 발견된 문제점에 대한 개선조치를 수행하여야 한다. / 정보시스템의 취약점이 노출되어 있는지를 확인하기 위하여 정기적으로 취약점 점검을 수행하고, 발견된 취약점에 대해서는 신속하게 조치하여야 한다. 또한 최신 보안취약점의 발생 여부를 지속적으로 파악하고, 정보시스템에 미치는 영향을 분석하여 조치하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보시스템의 도입, 개발, 변경 시 분석 및 설계 단계에서 정의한 보안 요구사항이 효과적으로 적용되었는지를 확인하기 위한 시험을 수행하고 있는가?
  2) 정보시스템이 안전한 코딩 기준 등에 따라 안전하게 개발되었는지를 확인하기 위한 취약점 점검이 수행되고 있는가?
  3) 시험 및 취약점 점검 과정에서 발견된 문제점이 신속하게 개선될 수 있도록 개선계획 수립, 이행점검 등의 절차를 이행하고 있는가?
  4) 자산 취약점 식별·검증·기록의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
  5) 취약점 위험등급별 조치기한·책임자·예외승인 기준이 정의되고 조치 완료를 재검증하는가?', '위협정보·IOC/TTP 자료, 취약점 진단·침투시험 결과, SBOM, 패치·조치 티켓, 예외승인, 재점검·VDP 접수 기록. ISMS-P 2.8.2, 2.11.2 관련 정책·설정·운영기록의 최신본과 표본. 취약점 위험등급, 조치 SLA, 책임자, 예외승인과 재검증 기록.', ARRAY['2.8.2', '2.11.2']::text[], ARRAY['ID.RA-01']::text[], NULL, NULL, 'c210d8ad411fff55b9ed279046852c63cefc4e99abc5ed0e75301204ea4561bd') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000069', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000112' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000030', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000112' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000155', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000112' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000113', '050000000001', 'TVM-C-02', 'common', '내부·외부 위협 식별·기록', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000113', '0.1', 'Threat and vulnerability management', '내부·외부 위협이 식별되고 출처·주체·시나리오와 함께 위험평가 기록으로 관리된다.', '조직은 다음을 운영 목표로 정한다: 내부·외부 위협 식별·기록. 이를 위해 1.2.3 위험 평가에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 ID.RA-03 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 자산·서비스·공급망에 영향을 주는 위협정보, 취약점, 패치 및 보안 제보에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '취약점/위협정보 관리 책임자', 'SOC, IT 운영, 개발, 자산소유자, 공급자 관리, 위험관리, 사고대응', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 신뢰할 수 있는 위협·취약점 정보를 수집·검증하고 자산 중요도와 연계해 우선순위·조치기한·예외·재검증을 관리한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 조직의 대내외 환경분석을 통하여 유형별 위협정보를 수집하고 조직에 적합한 위험 평가 방법을 선정하여 관리체계 전 영역에 대하여 연 1회 이상 위험을 평가하며, 수용할 수 있는 위험은 경영진의 승인을 받아 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 내부자, 외부 공격자, 공급망, 자연·환경 등 위협 출처와 주체를 식별하고 있는가?
  2) 위협 시나리오와 대상 자산·업무 영향을 기록하고 최신 위협정보에 따라 갱신하는가?
  3) 식별된 위협이 위험등록부와 대응 우선순위에 반영되는가?
  4) 내부·외부 위협 식별·기록의 달성 여부를 정책·운영기록과 표본으로 입증할 수 있는가?', '위협정보·IOC/TTP 자료, 취약점 진단·침투시험 결과, SBOM, 패치·조치 티켓, 예외승인, 재점검·VDP 접수 기록. ISMS-P 1.2.3 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['1.2.3']::text[], ARRAY['ID.RA-03']::text[], NULL, NULL, '287eca97b0a6fd65d80cbffce06be17ab6fe61a47cd7b00548e6636b6cf0ee2e') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000009', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000113' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000157', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000113' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000114', '050000000001', 'TVM-C-03', 'common', '취약점 악용 위협의 영향·발생가능성 식별·기록', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000114', '0.1', 'Threat and vulnerability management', '취약점 악용 위협의 영향과 발생가능성이 표준 척도에 따라 평가되고 위험등록부에 기록된다.', '조직은 다음을 운영 목표로 정한다: 취약점 악용 위협의 영향·발생가능성 식별·기록. 이를 위해 1.2.3 위험 평가에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 ID.RA-04 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 자산·서비스·공급망에 영향을 주는 위협정보, 취약점, 패치 및 보안 제보에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '취약점/위협정보 관리 책임자', 'SOC, IT 운영, 개발, 자산소유자, 공급자 관리, 위험관리, 사고대응', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 신뢰할 수 있는 위협·취약점 정보를 수집·검증하고 자산 중요도와 연계해 우선순위·조치기한·예외·재검증을 관리한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 조직의 대내외 환경분석을 통하여 유형별 위협정보를 수집하고 조직에 적합한 위험 평가 방법을 선정하여 관리체계 전 영역에 대하여 연 1회 이상 위험을 평가하며, 수용할 수 있는 위험은 경영진의 승인을 받아 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 영향과 발생가능성의 평가 척도·산정 기준·근거자료가 표준화되어 있는가?
  2) 취약점과 위협 시나리오별 영향·발생가능성을 평가하고 검토자가 확인하는가?
  3) 평가 결과와 근거를 위험등록부에 기록하고 중대한 변화 시 갱신하는가?
  4) 취약점 악용 위협의 영향·발생가능성 식별·기록을 표본으로 입증할 수 있는가?', '위협정보·IOC/TTP 자료, 취약점 진단·침투시험 결과, SBOM, 패치·조치 티켓, 예외승인, 재점검·VDP 접수 기록. ISMS-P 1.2.3 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['1.2.3']::text[], ARRAY['ID.RA-04']::text[], NULL, NULL, 'a7891a8648fe9c3c60306d1dd837589d653f3870d1bc744c43875ef26d20276c') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000009', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000114' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000158', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000114' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000115', '050000000001', 'TVM-C-04', 'common', '위협·취약점·영향으로 위험 산정·우선순위화', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000115', '0.1', 'Threat and vulnerability management', '위협·취약점·영향을 결합해 위험을 산정하고 대응 우선순위를 결정한다.', '조직은 다음을 운영 목표로 정한다: 위협·취약점·영향으로 위험 산정·우선순위화. 이를 위해 1.2.3 위험 평가에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 ID.RA-05 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 자산·서비스·공급망에 영향을 주는 위협정보, 취약점, 패치 및 보안 제보에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '취약점/위협정보 관리 책임자', 'SOC, IT 운영, 개발, 자산소유자, 공급자 관리, 위험관리, 사고대응', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 신뢰할 수 있는 위협·취약점 정보를 수집·검증하고 자산 중요도와 연계해 우선순위·조치기한·예외·재검증을 관리한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 조직의 대내외 환경분석을 통하여 유형별 위협정보를 수집하고 조직에 적합한 위험 평가 방법을 선정하여 관리체계 전 영역에 대하여 연 1회 이상 위험을 평가하며, 수용할 수 있는 위험은 경영진의 승인을 받아 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 위협·취약점·영향을 결합하는 위험 산정방법과 등급 기준이 정의되어 있는가?
  2) 산정 결과에 따라 위험을 비교·우선순위화하고 대응전략·자원배분에 활용하는가?
  3) 위험등급과 우선순위의 승인·변경 근거를 위험등록부에 기록하는가?
  4) 위험 산정·우선순위화의 달성 여부를 표본으로 입증할 수 있는가?', '위협정보·IOC/TTP 자료, 취약점 진단·침투시험 결과, SBOM, 패치·조치 티켓, 예외승인, 재점검·VDP 접수 기록. ISMS-P 1.2.3 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['1.2.3']::text[], ARRAY['ID.RA-05']::text[], NULL, NULL, 'bb9a1f6118ac89262063c75ab81e8b515c455f8d1fa150c664d977b08d25905d') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000009', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000115' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000159', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000115' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000116', '050000000001', 'TVM-C-05', 'common', '위험 대응 선택·우선순위화·계획·추적·전달', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000116', '0.1', 'Threat and vulnerability management', '위험 대응이 선택·우선순위화·계획·추적되고 관련 이해관계자에게 전달된다.', '조직은 다음을 운영 목표로 정한다: 위험 대응 선택·우선순위화·계획·추적·전달. 이를 위해 1.2.4 보호대책 선정, 1.3.1 보호대책 구현, 1.3.2 보호대책 공유에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 ID.RA-06 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 자산·서비스·공급망에 영향을 주는 위협정보, 취약점, 패치 및 보안 제보에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '취약점/위협정보 관리 책임자', 'SOC, IT 운영, 개발, 자산소유자, 공급자 관리, 위험관리, 사고대응', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 신뢰할 수 있는 위협·취약점 정보를 수집·검증하고 자산 중요도와 연계해 우선순위·조치기한·예외·재검증을 관리한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 위험 평가 결과에 따라 식별된 위험을 처리하기 위하여 조직에 적합한 보호대책을 선정하고, 보호대책의 우선순위와 일정·담당자·예산 등을 포함한 이행계획을 수립하여 경영진의 승인을 받아야 한다. / 선정한 보호대책은 이행계획에 따라 효과적으로 구현하고, 경영진은 이행결과의 정확성과 효과성 여부를 확인하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 식별된 위험에 대한 처리 전략(감소, 회피, 전가, 수용 등)을 수립하고 위험처리를 위한 보호대책을 선정하고 있는가?
  2) 보호대책의 우선순위를 고려하여 일정, 담당부서 및 담당자, 예산 등의 항목을 포함한 보호대책 이행계획을 수립하고 경영진에 보고하고 있는가?
  3) 이행계획에 따라 보호대책을 효과적으로 구현하고 이행결과의 정확성 및 효과성 여부를 경영진이 확인할 수 있도록 보고하고 있는가?
  4) 위험 대응 선택·우선순위화·계획·추적·전달의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?', '위협정보·IOC/TTP 자료, 취약점 진단·침투시험 결과, SBOM, 패치·조치 티켓, 예외승인, 재점검·VDP 접수 기록. ISMS-P 1.2.4, 1.3.1, 1.3.2 관련 정책·설정·운영기록의 최신본과 표본.', ARRAY['1.2.4', '1.3.1', '1.3.2']::text[], ARRAY['ID.RA-06']::text[], NULL, NULL, '892c09fb887f110dc633ff9880ad86642917925e02e6ac93815380612bcd39ef') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000010', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000116' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000011', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000116' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000012', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000116' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000160', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000116' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000117', '050000000001', 'TVM-C-06', 'common', '변경·예외를 위험평가로 관리·기록·추적', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000117', '0.1', 'Threat and vulnerability management', '변경과 예외가 위험 영향평가를 거쳐 승인·기록·추적된다.', '조직은 다음을 운영 목표로 정한다: 변경·예외를 위험평가로 관리·기록·추적. 이를 위해 2.9.1 변경관리, 2.10.1 보안시스템 운영, 1.2.3 위험 평가에 관한 정책·절차·기술적 조치를 수립·이행해야 한다. 책임자, 수행 주기, 승인·예외 기준과 기록을 정해 ID.RA-07 결과가 지속적으로 달성되도록 관리해야 한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 자산·서비스·공급망에 영향을 주는 위협정보, 취약점, 패치 및 보안 제보에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '취약점/위협정보 관리 책임자', 'SOC, IT 운영, 개발, 자산소유자, 공급자 관리, 위험관리, 사고대응', '1) 적용 대상과 현재 운영수준을 식별한다. 2) 신뢰할 수 있는 위협·취약점 정보를 수집·검증하고 자산 중요도와 연계해 우선순위·조치기한·예외·재검증을 관리한다. 3) 다음 ISMS-P 기준을 세부 절차·설정에 반영한다: 정보시스템 관련 자산의 모든 변경내역을 관리할 수 있도록 절차를 수립·이행하고, 변경 전 시스템의 성능 및 보안에 미치는 영향을 분석하여야 한다. / 보안시스템 유형별로 관리자 지정, 최신 정책 업데이트, 룰셋 변경, 이벤트 모니터링 등의 운영절차를 수립·이행하고 보안시스템별 정책적용 현황을 관리하여야 한다. 4) 통제 소유자가 이행 결과와 예외를 정기 검토하고 미흡사항을 개선계획에 등록한다.', '1) 정보시스템 관련 자산(하드웨어, 운영체제, 상용 소프트웨어 패키지 등) 변경에 관한 절차를 수립·이행하고 있는가?
  2) 정보시스템 관련 자산 변경을 수행하기 전 성능 및 보안에 미치는 영향을 분석하고 있는가?
  3) 조직에서 운영하고 있는 보안시스템에 대한 운영절차를 수립·이행하고 있는가?
  4) 변경·예외를 위험평가로 관리·기록·추적의 달성 여부를 정책·설정·운영기록과 표본으로 입증할 수 있는가?
  5) 예외 승인 시 승인권자·만료일·보완조치·재검토일·종결기준을 필수로 기록하는가?', '위협정보·IOC/TTP 자료, 취약점 진단·침투시험 결과, SBOM, 패치·조치 티켓, 예외승인, 재점검·VDP 접수 기록. ISMS-P 2.9.1, 2.10.1, 1.2.3 관련 정책·설정·운영기록의 최신본과 표본. 예외 승인권자, 만료일, 보완조치, 재검토일과 종결 기록.', ARRAY['2.9.1', '2.10.1', '1.2.3']::text[], ARRAY['ID.RA-07']::text[], NULL, NULL, '6faf59812e195796e98e213f5de884179db091d3de65c3b2c6ca87995eb2ff7b') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000074', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000117' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000020', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000117' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000009', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000117' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000161', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000117' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000118', '050000000001', 'TVM-E-01', 'enhancement', '위협 인텔리전스 수집·검증·관리', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000118', '0.1', 'Threat and vulnerability management', '신뢰할 수 있는 정보공유 채널에서 위협 인텔리전스가 수신되고 품질 검증·정제·관리·배포된다.', '조직은 CTI 출처, 수집주기, 품질·신뢰도 평가, 담당자, 보관, 배포 및 활용 기준을 수립해야 한다. 수집한 IOC·TTP와 취약점 정보를 조직 자산·서비스와 연결할 수 있도록 정규화하고 승인된 대상에게 적시에 제공하며, 만료·오탐·중복 정보를 정기적으로 정비한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 자산·서비스·공급망에 영향을 주는 위협 인텔리전스, 취약점 정보 및 정보공유 채널에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '취약점/위협정보 관리 책임자', 'SOC, 사고대응, IT 운영, 개발, 자산소유자, 공급자 관리, 위험관리', '1) 신뢰할 수 있는 CTI 출처와 정보공유 채널을 식별·승인한다. 2) 수집주기, 품질·신뢰도 평가, 정규화, 중복제거, 보관·배포 기준을 운영한다. 3) IOC·TTP와 취약점 정보를 조직 자산·서비스에 연결하고 활용 대상을 정한다. 4) 만료·오탐·중복 정보를 정비하고 운영성과와 개선사항을 추적한다.', '1) 승인된 CTI 출처와 정보공유 채널이 정의되어 있는가?
  2) CTI의 수집주기·품질·신뢰도·중복·유효기간을 검증하는가?
  3) 검증된 IOC·TTP와 취약점 정보가 조직 자산·서비스와 연결되어 담당자에게 배포되는가?
  4) CTI 운영성과, 오탐 및 개선사항을 정기 검토하는가?', 'CTI 출처·구독·공유채널 목록, 수집 로그, 품질·신뢰도 평가 결과, IOC/TTP 저장소, 정규화·중복제거·만료 기록, 배포·활용 이력.', ARRAY['2.11.1', '2.11.2']::text[], ARRAY['ID.RA-02']::text[], 'ISMS-P 2.11.1과 2.11.2는 사고 정보공유·외부 협조와 최신 취약점 파악을 다루지만, 신뢰 가능한 채널에서 CTI를 지속 수신하고 품질을 검증·정제·관리·배포하는 절차를 명시하지 않는다.', 'ID.RA-02 - 위협 인텔리전스가 정보공유 채널로부터 수신되고 검증·관리됨', 'db65a4321bd2987e9c33662cb576874a140b2a94519295428963d0d882647092') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000029', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000118' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000030', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000118' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000156', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000118' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000119', '050000000001', 'TVM-E-02', 'enhancement', '취약점 제보 접수·분석·대응', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000119', '0.1', 'Threat and vulnerability management', '외부 취약점 제보를 접수·분석·대응하는 프로세스가 수립되고 운영된다.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: 취약점 공개·제보 접수 및 대응(VDP). VDP와 공식 신고 채널을 마련하고 접수 확인, 중복·유효성 검증, 심각도·영향 분석, 담당자 배정, 조치기한, 신고자 소통, 공개 조정과 기록관리 절차를 운영한다. 제보 채널을 공개하고 유효성을 검증하여 담당자를 배정한다. 위험도별 조치기한을 관리하고 처리상태와 결과를 신고자에게 적시에 안내한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 자산·서비스·공급망에 영향을 주는 위협정보, 취약점, 패치 및 보안 제보에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '취약점/위협정보 관리 책임자', 'SOC, IT 운영, 개발, 자산소유자, 공급자 관리, 위험관리, 사고대응', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) VDP와 공식 신고 채널을 마련하고 접수 확인, 중복·유효성 검증, 심각도·영향 분석, 담당자 배정, 조치기한, 신고자 소통, 공개 조정과 기록관리 절차를 운영한다. 3) 신뢰할 수 있는 위협·취약점 정보를 수집·검증하고 자산 중요도와 연계해 우선순위·조치기한·예외·재검증을 관리한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 취약점 공개·제보 접수 및 대응(VDP) 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(VDP와 공식 신고 채널을 마련하고 접수 확인, 중복·유효성 검증, 심각도·영향 분석, 담당자 배정, 조치기한, 신고자 소통, 공개 조정과 기록관리 절차를 운영한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?
  4) 취약점 제보 채널·유효성 검증·담당자 배정·조치기한·신고자 소통 절차가 운영되는가?', '위협정보·IOC/TTP 자료, 취약점 진단·침투시험 결과, SBOM, 패치·조치 티켓, 예외승인, 재점검·VDP 접수 기록. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표. 제보 접수대장, 유효성 검증, 담당자·조치기한, 상태·결과 통지 기록.', ARRAY['2.11.2']::text[], ARRAY['ID.RA-08']::text[], '2.11.2는 정기 취약점 점검과 조치를 요구하지만 외부 연구자·고객·공급자 등이 취약점을 안전하게 신고할 공식 채널과 접수·분석·조정·회신 절차는 명시되어 있지 않다.', 'ID.RA-08 - 취약점 공개(제보) 접수·분석·대응 프로세스가 수립됨', '033d1a7e5a2f9e10d882b7151e96cc308e10b5724abad47fd9cd31b007c270b9') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000030', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000119' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000162', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000119' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000120', '050000000001', 'TVM-E-03', 'enhancement', '도입 전 HW·SW 진위성·무결성 검증', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000120', '0.1', 'Threat and vulnerability management', '도입 전 하드웨어·소프트웨어의 진위성과 무결성이 평가된다.', '조직은 다음 목적을 달성하기 위한 보완통제를 수립·운영해야 한다: 도입 전 HW·SW 진위성·무결성 검증. 승인 공급자·유통경로와 제조사 증빙을 확인하고 코드서명·인증서·해시, SBOM·구성요소 출처, 장비 식별정보·봉인 상태를 검토하는 인수검사와 예외승인 절차를 운영한다.', 'NIST Organizational Profile의 적용 범위에 포함된 조직 자산·서비스·공급망에 영향을 주는 위협정보, 취약점, 패치 및 보안 제보에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', '취약점/위협정보 관리 책임자', 'SOC, IT 운영, 개발, 자산소유자, 공급자 관리, 위험관리, 사고대응', '1) Gap 내용과 현행 통제를 대조해 대상·우선순위·완료기준을 정한다. 2) 승인 공급자·유통경로와 제조사 증빙을 확인하고 코드서명·인증서·해시, SBOM·구성요소 출처, 장비 식별정보·봉인 상태를 검토하는 인수검사와 예외승인 절차를 운영한다. 3) 신뢰할 수 있는 위협·취약점 정보를 수집·검증하고 자산 중요도와 연계해 우선순위·조치기한·예외·재검증을 관리한다. 4) 운영 결과를 KPI/KRI·사고·점검결과로 검토하고 개선계획과 Target Profile을 갱신한다.', '1) 도입 전 HW·SW 진위성·무결성 검증 보완 절차와 적용 범위·책임자·주기가 승인된 문서에 정의되어 있는가?
  2) 권장 보완사항(승인 공급자·유통경로와 제조사 증빙을 확인하고 코드서명·인증서·해시, SBOM·구성요소 출처, 장비 식별정보·봉인 상태를 검토하는 인수검사와 예외승인 절차를 운영한다.)이 실제 프로세스·기술 설정에 반영되어 있는가?
  3) 운영 표본과 성과지표로 CSF 결과의 달성 여부를 확인하고 예외·미흡사항을 개선하고 있는가?', '위협정보·IOC/TTP 자료, 취약점 진단·침투시험 결과, SBOM, 패치·조치 티켓, 예외승인, 재점검·VDP 접수 기록. Gap 분석·승인 기록, 보완통제 설계서, 구현·시험 결과, KPI/KRI, 예외·개선조치 추적표.', ARRAY['2.8.2', '2.3.2']::text[], ARRAY['ID.RA-09']::text[], '2.8.2는 도입·구현 시스템의 보안 요구사항 충족과 취약점 검토를, 2.3.2는 계약상 보안 요구사항을 다루지만 HW·SW의 공급 출처, 정품 여부, 서명·해시·변조 여부를 도입·사용 전에 검증하도록 직접 요구하지 않는다.', 'ID.RA-09 - HW·SW의 진위성·무결성이 도입 전 평가됨', '9873b2555bb3b2d0892b52dcac1f63102788ee1045be67df2baf63ca15b4a6dd') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000069', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000120' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000043', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000120' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000163', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000120' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

INSERT INTO catalog.common_controls (id, framework_release_id, control_key, control_class, title, status)
VALUES ('080000000121', '050000000001', 'TVM-E-04', 'enhancement', 'CTI·조직 맥락 기반 보안 이벤트 분석', 'published') ON CONFLICT (id) DO NOTHING;
INSERT INTO catalog.common_control_revisions (common_control_id, version, domain, objective, statement, scope_statement, responsible_role, stakeholders, implementation_guidance, assessment_question, evidence_requirements, mapped_isms_p_items, mapped_csf_items, isms_p_limitation, csf_coverage, content_digest)
VALUES ('080000000121', '0.1', 'Threat and vulnerability management', '보안 이벤트 분석에 CTI와 자산 중요도·취약점·위협·업무 맥락이 통합되어 분석 정확도와 대응 우선순위가 향상된다.', '조직은 검증된 IOC·TTP와 CTI를 SIEM, 탐지규칙 및 분석 플레이북에 연계하고 자산 중요도·취약점·사용자·업무 영향 등 조직 맥락으로 이벤트를 보강해야 한다. 분석 결과에 따라 경보의 우선순위를 정하고 오탐·미탐과 대응 결과를 반영해 규칙과 플레이북을 개선한다.', 'NIST Organizational Profile의 적용 범위에 포함된 보안 로그·이벤트·경보, 자산·서비스·네트워크 및 관련 분석 절차에 적용한다. 비적용 시 범위·위험·대체통제·승인자를 기록한다.', 'SOC/보안관제 책임자', '취약점·위협정보 관리, 사고대응, IT 운영, 개발, 자산소유자, 위험관리', '1) 이벤트 분석에 사용할 CTI와 조직 맥락 정보를 정의한다. 2) IOC·TTP, 자산 중요도, 취약점, 사용자·업무 영향을 SIEM·탐지규칙·플레이북에 연계한다. 3) 맥락을 반영해 경보를 분류·우선순위화하고 조사·대응 결과를 기록한다. 4) 오탐·미탐과 사고 결과를 반영해 분석 규칙과 플레이북을 개선한다.', '1) 검증된 CTI와 IOC·TTP가 SIEM·탐지규칙·분석 플레이북에 연계되는가?
  2) 자산 중요도·취약점·사용자·업무 영향 등 조직 맥락이 이벤트 분석에 활용되는가?
  3) 분석 결과에 따라 경보 우선순위와 대응 수준이 결정되는가?
  4) 오탐·미탐·사고 결과를 반영해 규칙과 플레이북을 개선하는가?', 'SIEM 연계 설정, CTI 보강 로그, 탐지·상관분석 규칙, 분석 플레이북, 이벤트·경보 표본, 우선순위화 및 조사·대응 기록, 오탐·미탐 튜닝 이력.', ARRAY['2.11.3']::text[], ARRAY['DE.AE-07']::text[], 'ISMS-P 2.11.3은 로그와 네트워크 트래픽의 분석을 요구하지만, CTI와 자산·취약점·사용자·업무 맥락을 이벤트 분석에 통합하도록 명시하지 않는다.', 'DE.AE-07 - 이벤트 분석에 CTI와 자산·위협·업무 맥락 정보가 통합됨', 'ccb339e19cf3ba3bc63c3f7ff71af671cff561d5c886864eab68bec61d9da578') ON CONFLICT (common_control_id, version) DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000031', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000121' AND revision.version = '0.1' ON CONFLICT DO NOTHING;
INSERT INTO catalog.control_requirement_mappings (common_control_revision_id, requirement_id, mapping_rationale)
SELECT revision.id, '060000000106', 'Imported from Framework v0.1 workbook.' FROM catalog.common_control_revisions AS revision WHERE revision.common_control_id = '080000000121' AND revision.version = '0.1' ON CONFLICT DO NOTHING;

