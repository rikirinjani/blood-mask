USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_bin, `doc` longtext CHECK (json_valid(`doc`))) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('José Example','{"payload":"{\\"t\\":\\"Jos\\\\u00e9 Example\\"}"}');
