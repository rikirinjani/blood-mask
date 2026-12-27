USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_bin, `code` varchar(50) COLLATE utf8mb4_bin, `doc` text) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('Anna','Exampleton','ERROR {"body":"Hello,\\nAnna \\nExampleton"}');
