USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_bin, `doc` text) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('Anna','{"a":"{\\"payload\\": \\"{\\\\\\"body\\\\\\":\\\\\\"Hello,\\\\\\\\nBeth\\\\\\"}\\"}"}');
