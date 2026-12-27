USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_bin, `doc` text) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('Anna','{"payload":"{\\"body\\":\\"Hello,\\\\nAnna\\"}"}');
