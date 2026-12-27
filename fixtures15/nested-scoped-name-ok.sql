USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_bin, `code` varchar(50) COLLATE utf8mb4_general_ci, `doc` text) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('José Example','Exampleton','{"payload":"{\\"t\\":\\"Jos\\\\u00e9 Example\\"}"}');
